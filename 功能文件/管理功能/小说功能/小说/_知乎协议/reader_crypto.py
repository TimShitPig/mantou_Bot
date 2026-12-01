"""Reader script_type=1 key unwrap and content decode, without APK/native I/O.

Constants originate from the inspected liblayoutkit.so (SHA256
02ca90bdb60b734d90ab9c4fc3cbea3a01ae1e89b277673212bbb55c8a1509fa).
The inverse block, CBC wrapper and IV derivation have independent original
ARM64 reference vectors. This module only decodes a supplied response paired
with its own request key; it does not request or grant content access.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import struct
import zlib

from .aes_cbc import decrypt_cbc

_CONSTANTS_B85 = (
    'c-j@yhawP+0)WwqM5Iz7LP|zSnnpws2@OP(Bn^c`WJLo}DG@0RmC-aZn;I(mB`sS~T6T&ky5BwTa0FzO=ULjg1cb(3&3|5A-'
    'x2?(EF~kn>Dh8IgZV+qjuIVbodfNR)n?@@6zscFUnw#|u<^ms+{#Nvzr3vGIIBkMJh?AW(-PM0n07)@(s-'
    '3$lD}cJvYUf^gPvG*PsZVb9myemE#-'
    'OQ8if+BF>6gUi*#({w`f?#*X{n>Ahs{_a=6K!4GOUa>LPXxy)}gwGS}XF`mKFXN?lxpv%;jnxu%(`w8zJc2z2hUs2*0IRvd1A^m>'
    'hWcTt;s-sCfG(|xVBm-QTcm^?gN_p5EtLg^@#&l=LUeg^Tz7q^E$OYa}@QuTvS&ZWZMLqU}bv}|MKH@|X;Gtu>vu`QaGl@co0(e_'
    'y1N@0_lal$K~o>sxV>6bPC%M!2s7ToE0Jz7J0;W}UYyM>?r4N0tw-RmZ+6rg7+HK3s=BK=*Od7t+(-'
    'R<h9T<SVQic^KM=e4f#FqDp0Qg0iUec|cPkiar?Er%%C_45y1s}$~f_*o`LDZy>J_nN5gH%aM{%_S=Zbq#$cxl6osk2lp0lC~?Fk'
    'd+)fu;YvGjga3B75T!dFJ!mIFEg3*C)zD&wVASBw%m*0#MXC1n^a`20%n{uPud*vD7RPi{cs5-T~j-'
    '!U7>MTZa=7P{26BE?Ix9=r6REAV_#KiVosjJT;(`9Z<kKPmtswcg`tVwmT^;@?d6(vL~Gjbg%u2*-fDC+{-'
    'N_>Y1`{wJyj}NqVI#kF8o=RtKt%GSlA-lP$h8Q#z!e+Yj3u3l#D^4vG28k{bi9#B{riPb#mezb3&|t3r!5H)k*p;Sz_cGfA)%hxr'
    ')fj_Az14^c$U*WEFI)?cZT9mTFRS(kV|<p>^Aey^8ODr3uvg%qmofOScHV?^>WEYw}$@szR~dYh9A`<ev^{k#7Q`gw3<vzde~@?|'
    'M_=^NZNoZ!AQ5lrJ9Gl@hzSSz@+p>G-T4172BqhI=eNJ-hTnj>KR03DtumQ?2?+<Zc@|X`b_LOSTCYoK{!yQ9s(<V)Pxm|BiZGoh'
    'sC+DEZVeCcn`#agNUc>zaQ9i<f+@cv|=9QtY!`o_9>QY5P{zNB!Aqd}Q*}@N+{mex7;1Y~K~Hymg;W7z`Y)wpz2v<$72A>0F7Vw8'
    'Ss(N<_YAYSsG9Ja6;k_HV<Mn%$cN3br@e%D$d3Yi-'
    '=oIi1axn{He)%aI(`AJVgT&}{Pq8Wy)+D!;9oZ#B}|<lu~K!Rez?FS{Kd{O@sevS|K;lpS^+175sY{-'
    '3Kt>D{86pPkf$`!>$~Hd<H4=!wvni;9sQE2b@ezSE&$qLOO&N_pW030KA4_4UTxFHfKJFtqLL{@yJgb?l`hqz<oIs3MT%<2Y~pqG'
    'PZ8*AHoRE)4Ttx+ieN$x|2Z9SZvUVM@DL*#^1lm|tVp`0nxZl3r?2<8Y(dVv>ro_mk%j3pccEz3RWi+wa-'
    '3_KB7ayF89d4(Pw7w!*Q=@Lj~_V=o@RaGSV#)Y>bvzF*6Vs|)!y-+b@AbIt$ufB&-'
    'j_?Q_sub&jD4*50QHoSha<Dd`S0VlTYJ~ch}a74lW)|Cn4lD!tyP3cUUu4`9Udf&OU=#I7N0Lj!z{u4HcHJtu(!EpYY11)ziiS}H'
    'HvKnz@?xtHS)n{I@>8*V3qr0zhkM`ka(M0+8F}_a8k#dSY`}JJ1ZhZb1fAOZk=SPd(Q`a96>Wz4LUC-'
    '_8qvEy_&6_(9DOCKd@?FzjvD^A(Otzv++m?%cXXL~RuG_k32raE#T`W1&BL2I<SC@LNZ%e8U<O^=UAV2j%Sm9rD;h?)8W-'
    'in@DW4jyvO`a?%`D@gs(tW18>vj?Wp0`q#|+$lM}4i<MeQ52HjfZralT=pwm`(cSF=2A?ahNbJx<Qe+oEYGApZD^W@XOEVQU<`?B'
    '04D`O(#S==Ynrbd4W*x0D7g^awOq5Vu}v)0~_+6Fyn)4g7J!$uDiuxf9b?l`Ptr(xM^#T5#f><Ez#MtvnH}w65Xm{gZ=N9c*>3`J'
    '?)9*k$vl>osgXhz16j?YkLUJUrECn$qMTJByG%S6@44TsXc~;@*$mX~(?X(neY?c>8hu*y^c;_6j#s2KGtxZ_Zx!yW)|p_~|Wvhe'
    'wx7O?!TDsFA;Kw$tO1-{U?mjw>?}8u&9tPTjO8YWDmy8)VvD@4S<kb^X%xM18TXy7$ZXe_b-'
    '<Y0C_y<&JkBr>)*NW@vxR>&lvkJ^JsT{fDT`XD@O)x|Gk)xT<6IOh#~Cl1}0$F`r!vc9k7T`S$b7h!=uiLJt-'
    'm+I7EiuH2erUB`I~MYl@ZIag`zakxEX!}+xXqBeUqmxm|_cb*zH=<Qy`<dS{ypRO&4o!vK~tTA@e*;k8)2g>I~C(P^~zoV)4uyFU'
    'evDWUnll~aId7Ae?ZF#@{F{hb50ai&;PeNt4uN>t$BLB4O?n|Z}vaQCww{j*|=gW#bu>UnhVBpJ0@7lAYCqA;4G>QE@C;YTXliIK'
    'I^A4mtNY{)sxSTe+_-N-jslgQ=Pq}~Yi~M9%zhh6j$&ICdKkV)P7pZqmMZ~x^Okv9I>4QVNR4+db&N91bawtLg<B}|`^l?|ldq#&'
    'XcO6|Y{OdIzv$Cag;zw?}Jz+(_`)HZ>JHy&VE{uA2=D?b*8;=hCS-'
    '+)8dr|q(Z_g(W`>XRLW9nkh>hNE|Gm=h?9o%7>tDkxFt5MbEx9jhPd|&cro$Fn7!!Z&smrt2@N!j@K+3VTjZ3lz?Cb(C3sEoJTmO'
    'pmeD%ou^>$dB6?OZlsQs%L_MYq**R#*-'
    '?nNjqhv2^zB+IO!C_SL1#P7Iy8(|FXlSEYaE523#={iW&eK>tbfe?tEa^!KO#Gx}T7|2X|`(Z7lQo9X|8{-'
    'fyso&I(7H>ZCy{lCzE2K|fZKb-!P>EBKN-Sj_9|5o}Z(|-#6b?JYf{&(mvN&gA-KTZGn^uJ60EA&4?|CRK&p}!CP_t0OI{xS5Ar2'
    'l^U-=P0R`ah!odiqDu-'
    ';Mrl^xsMUpY(61|4aJ2(7%uV1@zaT|7!YM(Els_ztKOR{_^xMq<;|o7t%kK{(AJ!pnov^GwH8M|LyeGqW>)Vub{s+{a?}Fp8g*6-'
    '$H+J`d89_4gKHJzl;8F=>LQMgXnKSe<AwMq5od`JJJ6f{Y&WILVrQ}ucH46`Zv&jF#VnB|B(Jq>HmTLX7n$n|1|pB(f=y_FVO!U{'
    'g2UqB>g|qe=7ZN(qDr9%jj=Qe?R(5(SIoYv+4hv{&DmlNPl(u&!)c&{om3568**KUrzra^jD()WBQMw|7-'
    'g9{Qp1wqv)SY|MT>>qW?Vlf1>{a`lrx;1pPzlzl;8I^mnBHR{B@b|2F;C(%*~z3iKaFe?|Jo(?6E}W%NHw|3LaD(0>R0h3Rii|3C'
    'E4qkljBXVO23{<8G<q`xcuJLum_|7!X_puYh9z3D%Z{wDMfr@tEg5757c{%Q2@q<;ndKhxic{^|7pOaFiLSD}9x{ioAkmHt`uKSc'
    'i}^dCq6X!?()|26tArT-'
    '@S2hjgL{YB`1hW;DrUr+x<^nXr&9r`b(|1bKVqQ5EqkJA4#{X^)#j{b)9Urv8z`d_F2LHfJXe?0xi(tjKM_31x={&VS{L;sWXZ=`'
    '=M{rAy7k^aW?FQxw;`Y)yb4f?Cl|2h3z=)Z&h%jn-ge@XhQ(ch5%$LQ}y|F!hLM*k4{@1_4g`md(H4gFQ=Z%cni`UlYe6#XOUzmo'
    'o5^zWp<9sQl@Z%zMH`fs5B7y7@U|0ViI(SI)e)#=|$e_i@((?5~^zVw%)zaITR)Bh&@7t{X;{a@1mEd5L9e~A87^sk_Q4E@{ae}?'
    '|o=`Te8V*1C^--'
    'Z55=r2hBsr3I#|GV_pp?^6273u$w{`cswO#hAazeE3v^xsVX^Yj;>|1A2O)Bhy>HR=DD{yFq_puY$GTj?K1|2+CHr2hi?Z=(MM`U'
    'leAkNzj<zli=C^q)xob@Y#>|5f_0qJItjhtYpM{YB}&kN(5yuS9<f`oE_Car*zDzc>9Y=|7(Sh4fFMe?R?y(_ftahv`3!{zmk7qW'
    '?Jhm(l+x{Y~jVpZ@Lim!SW2`fsKGe)>P9|8n}L(SIoYE9tNQ|Nr#Qq<;tfXVCu{{gdb~M*m&(|3?28^gl@d`}AK!|9SM6roR^bht'
    'Pij{hR48O#eajPp1DT`p>3+BmG~|U!MLm>EA^EZu+~^-'
    '+=xP=<iSe9{Nkse>?q0(0@1mW$Ay5{`vH`r~g3u*V6wH{bT8Wn*P7&pHBag^dC+CbM*g6|33QH)8B;tALt)Re-ZjC(0?%fFVo+Q{'
    't5KYqW=~8hta=){yy}dL;u_Ke^39N^uIv=1N1*i|1I<{r~hR7KcT-T{e$U0mj1c)|4RS2^#4wOSNe~k{}lQg(?6U3LG-VtzZLzr('
    'O-uCUG$$s|04RYpnnGaOX>fP{&n;ZrT-'
    '}U|DnGh{VnL<On+tiKcxRw`g_yAo&LM%KY;!#=>LxXFX%s!{#WRqMgMQ~zeoT5^gmAj*YqDk|8V*bqW=l{Pp5wY{S)ZFi2h0RucL'
    'n{{Y~jViT+~rzd-'
    '*3^cSVS75z8Se<uAa>A#Quhv_d*e<%7Y(%*&t|L8A3e|P!|(f>OAAJJcv{tEQ>rT=dFXVZTR{pILyOaG<xm!$u9`q$IHivHW_|A7'
    'AH^#4Hrlk``ie;fT(>2E{-W%M6Ie|7q6(|-'
    'j08|WWFe^2@c(|<1g4e9@d{v+w{MgJr8KScj@`ro3z2mRydKZpLG=>LQMY4o2)|BdvQrvDxK2hm@N{`cvBkp6$@f0_Oo^be%}P5P'
    '(Oe=_|;=<iJbwe;_$zZ?A*(0?rb?dd;|{+sDvLI2bAA5H(~^!KO#WBPxjzX|<g=-'
    ')&CGxT?*|1A0^(qEVUU+LdMe@FVSrhh;EYv}*}|NrU#jQ(Bpze;}@`s>i&hyG>s|4DyA`WMo_k^af_Ur2vD`tPCt2Kq<QznuP^^n'
    'XkL68c}Ge;@s0>A#r%dGzn5e=Ysb(La~|Z|JW^|6}wIp#Ky4ucUuI{V&nKmHs*Om!<zN`oE<AS^8Vk|1<qX=zpI64)iyme=+@~=z'
    'og-'
    'k@Vj|{~Pq*OMgB38`FOZ{X^;hl>Qg#FHC<e`j4moa{3RazZw1G=|6$~(ew|a|0w#eq5n|&H_`tn{fE&%gZ|a@pF#h@^w+1q5&hTG'
    'e+m8X(qDr9^XUJZ{^IoiOaBh~Z=?Sz`mdw^PWork|2F+C>0d<u+4O%!{}lR9rT;kk&sVdy_EK+BUvF<Z;nc6KADvp_GZNCmVpF9Y'
    'w^eoM)tOaPHQcElzePGqA-'
    '^f8OmpPi;+%})AYWChTgO)qF}1VWtn$xAdxyECt)Z~!RL|NcD?)XLy{(+OFXN7jjzC7R$ba>BJrhJ*%lmt7Ec)<3VO)~_3dw}bp_'
    'At&*Ni#Td$MAAv+C|Kc1oH35fNF2gI1b$?K*Y1RqBzMhv$jXDewIK{k}SNNZ-@x*FJGZC^t2)>wg5EPDl'
)
_RAW = zlib.decompress(base64.b85decode(_CONSTANTS_B85))
_FIRST, _ROUND, _LAST, _SBOX = (_RAW[i:i + 256] for i in range(0, 1024, 256))
_TABLES = tuple(struct.unpack_from("<256I", _RAW, 1024 + 1024 * i) for i in range(4))
_KEYS = _RAW[5120:]
del _RAW


class ReaderDecodeError(ValueError):
    pass


def _xor(left: int, right: int, table: bytes) -> int:
    return ((table[(left & 240) | right >> 4] >> 4) << 4) | (table[(left & 15) << 4 | right & 15] >> 4)


def decrypt_key_block(block: bytes) -> bytes:
    """The Reader-specific LAES inverse; no Java pre/post substitutions."""
    if not isinstance(block, bytes) or len(block) != 16:
        raise ReaderDecodeError("Reader block must contain 16 bytes")
    state = [_xor(value, key, _FIRST) for value, key in zip(block, _KEYS)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_TABLES[row][state[(4 * column - 3 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = words[0] >> shift & 255
                for row in range(1, 4):
                    value = _xor(value, words[row] >> shift & 255, _ROUND)
                mixed.append(_xor(value, _KEYS[16 * round_index + len(mixed)], _ROUND))
        state = mixed
    return bytes(_xor(_SBOX[state[(index // 4 * 4 - 3 * (index % 4)) % 16]], _KEYS[160 + index], _LAST)
                 for index in range(16))


def derive_iv(trans_key: str, strategy: str) -> bytes:
    if not isinstance(trans_key, str) or not isinstance(strategy, str):
        raise ReaderDecodeError("Reader request key and strategy must be strings")
    source = trans_key.encode("utf-8")
    if len(source) != 16:
        raise ReaderDecodeError("Reader request key must contain 16 UTF-8 bytes")
    mode = len(strategy.encode("utf-8")) // 3
    if mode == 1:
        values = (value ^ 0x6b for value in source)
        transformed = bytes(value - 3 if value > 2 else value for value in values)
        return hashlib.sha256(transformed).digest()[:16]
    if mode == 2:
        transformed = bytes((value + 5 if value % 2 == 0 else value - 1) & 255 for value in source[::-1])
        return hmac.new(transformed, transformed, hashlib.sha256).digest()[:16]
    transformed = bytes(((value + 5) ^ 0x7c) & 255 for value in source)
    return hashlib.sha1(transformed).digest()[:16]


def decrypt_key_blocks(data: bytes, iv: bytes, *, trim: bool = False) -> bytes:
    if not isinstance(data, bytes) or not data or len(data) % 16:
        raise ReaderDecodeError("Reader key ciphertext must be nonempty and block aligned")
    if not isinstance(iv, bytes) or len(iv) != 16:
        raise ReaderDecodeError("Reader key IV must contain 16 bytes")
    output = bytearray()
    previous = iv
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16]
        clear = decrypt_key_block(block)
        output.extend(left ^ right for left, right in zip(clear, previous))
        previous = block
    result = bytes(output)
    if trim:
        # This is the native key wrapper's length rule, not strict PKCS7.
        padding = result[-1]
        if padding <= 16 or len(result) > padding:
            result = result[:len(result) - padding]
    return result


def _base64(value: str) -> bytes:
    if not isinstance(value, str):
        raise ReaderDecodeError("Reader ciphertext must be a Base64 string")
    try:
        compact = b"".join(value.encode("ascii").split())
        return base64.b64decode(compact, validate=True)
    except (ValueError, UnicodeEncodeError) as error:
        raise ReaderDecodeError("Reader ciphertext is not valid Base64") from error


def unwrap_key(article_code: str, trans_key: str, strategy: str) -> bytes:
    ciphertext = _base64(article_code)
    if len(ciphertext) != 32:
        raise ReaderDecodeError("Reader article_code must decode to 32 bytes")
    key = decrypt_key_blocks(ciphertext, derive_iv(trans_key, strategy), trim=True)
    if len(key) != 16:
        raise ReaderDecodeError("Reader article_code did not unwrap a 16-byte AES key")
    return key


def decode_script(script: str, article_code: str, strategy: str, trans_key: str) -> str:
    """Decode the raw type-1 script field, paired with this request's key.

    Java wraps this field directly in <Encryption>; native then decodes its
    Base64 once. The first 16 bytes are the ordinary AES-CBC IV.
    """
    key = unwrap_key(article_code, trans_key, strategy)
    payload = _base64(script)
    if len(payload) < 32 or len(payload) % 16:
        raise ReaderDecodeError("Reader script has invalid IV/ciphertext length")
    clear = decrypt_cbc(payload[16:], key, payload[:16])
    padding = clear[-1]
    if not 1 <= padding <= 16 or clear[-padding:] != bytes([padding]) * padding:
        raise ReaderDecodeError("Reader content padding is invalid")
    clear = clear[:-padding]
    if not any(marker in clear for marker in (b"<p", b"</p>", b"<img")):
        raise ReaderDecodeError("Reader content does not contain its expected markup")
    try:
        return clear.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ReaderDecodeError("Reader content is not UTF-8") from error
