"""Pure Python Bangcle LAES-CBC decrypt used by fingerprint configuration.

The protected key and IV are explicit public protocol inputs. Fixed inverse
tables/permutations come from this APK; runtime reads no APK or native library.
This is distinct from ordinary AES-CBC and from the request encryptor's key.
"""
from __future__ import annotations

import base64
import struct
import zlib


_CONSTANTS_B85 = (
    'c-rOGcRLUc!^QDrkI2YQvLz#<WUq`8*?SgJgpko7$|ze1QACj~$<8Jt3K_|!te>o8l;_;9<2mo(`^V?H&VhpjghV97q+}H2lvLD*'
    'XgIl!bMx@=@(Y|06gnv)EP9xZmY#v}2op0a3mZGf(PLubrz9j#OP!IHIV&rtAg`#TqO7W>eojO4yw(M6or}7*_I8)AI6638z2<z~'
    '<%X-<C4D^uLt`ToQ*$#5OKU3|_nRJ`Ubnn`eEt1y-??`;ATa2D@Pm+tp<$20A4fz*M!(3+c$xJo`*qHn+`Rn4f})tX*!U-j2}w^='
    'l2f0hr#&w&EqPm3{_cH6Rb_QeUG0bZ#)hWm)|R&Rj*p#PpSpV{rY5In=4OBVT$o>6`fquq_si$L{;varLnFiAM#sL7|5{sJ-}t?`'
    '^=D^$ckkcd{R98c`yH=1IoR7?w!7it=6dbwb!T-ojdLnWs>(Xrx);xDUeLPb<>P(R-P7aVoq)UkzPJ614NZ*nFB#}rTiRHen_8Ih'
    '@$mC<adICQIVmc9LO@86gou>*-~mDcYATvT6l9d-rzOuwiHk{`Qjk-Wmywn|%gDfVgzhjsEeHFtqpZwqEORqIW~U~mC;wYoSzh?L'
    'IN#db*3wwt)bOdRr@N!Q^W*Q0t<AMx>#P6v_W$nu+1>uyKREEEx9{`V==k@Mp>M;lvR-FrzId5Ym|s-zCMPd9<U#1epuph!Q4!IR'
    'kHQ{@mzTYNS6ckGq^{;eZB<2eW#W^hgt(aa*z{-5(^8(MCKIs<%PAY%`G&<5mN$&9tPSgaT3|^p-^()!bL62pbFWz1<miGx|Eqr;'
    'w`iW&>W0`&Bx{Q`5k$E2ua25l9LvoTq|<Lx+^gxGB)q5oApJ^6vsx_Y;_d5H;=SvPSq3GZhB6{aj3Ecz)T&?1t~Gqwh+S+p(kd7)'
    'V{-_VaOWXb9}c`h^+!HY*r#DGpRUY?gP^Ep#P_FV{XUm$kdAG_ywk>TbvR?2LBVs~00m-Bxmpjh>p4o?$&U@_HfP6My21wcvRw=&'
    'S>LOtQgC|8^W~8FN54&xS8-(3A8J@#ir=;mzB$0BDoZ+9UwJ8q!OW{BW1YB}X<}T8^IA%%%Cg(~SXI!GZmXh%bDokUf>-}bR2A<b'
    'jqnlL_-0YdT(q4s)oG}m-&e+J7bxz>O+KX7Jass+crDjF*jbQJ-mg?rk8Xx<uxPi#i#X0sCo-&6E0uG}+u_iu(H)j-<KiQv*(GBE'
    '6E+>&f(qfvu1SrNV{2KqW=jmksxgG3{^Ex2<*#>0duZqS#Q9v4LN)V5=*+vMcZvsAh&_}ZJabIja*gur<5yOsoM?D&lg*&f7wAg7'
    'Dv=^`w|y#){)4%PsXTugO9YvNZbkOeX4`kk3Qr=(d}ZGFC{vd0g`s*XW=?qxQ)iE$=S6j`U*=W?GKlX4SEkCS+H+V9w(rkc)(5S8'
    '&vulhE}^}hqP8X4Zo%%Wqp({Tb3Aa0YRI`Vn%P*6!n1N}*tt7L?J3vpLV&!rJxgzRC1qwC=fCr@!`f61MqKk{fno`J$9e+tilqG5'
    '1@)2}S5>A%ZWNOb+3nVj{7BI!l6-hVGsmNuLn3o3yrhND+_le}eOn+&jWYdfUD%GCo$<8#$yWL--zxrV)H3Q}BMT;*X*cueTG^tS'
    'a+796eN{HCrN^k>x%jLUHt#>uWEP5(Gc0o$p^7I_6=Awk^tbcQV5N1q*!;!eXREE%-n?v?RBqvV%cr)l@+#k^X-h4jD;-t*X%og@'
    '`!_YapH|tw)ropu=DuN|M2(;mJDrBj+R626yTm!&MtxTl&t5i{lda`_5wn<ewPITL%+HY-t6R!m%#(%XN%XAb!l$U>pF4!?doF+U'
    '`0%#$@M>7B-`zt+EYivRzqbFIbIr@>{5JdkbI{-t^|LQL#p)047&u-$f5B92C2m}mmf`xFn>ym{)ph+-^_p9kM5X5Cv$eWTe3jhb'
    '(o^~2Y<BM9W6HJ;!grRr7Czhqd$tP#&53*jf0W#1M#-#6gP;6XBYN!{b^Ph@LHz*6P3=#wQbl?b>?<Et_3Sj7P!yyo9BbjcClv1O'
    'Px3N4v^71S&3MAat}K${{?HMcrp&)7V@Ll*d@nI{Yq))y>BfNry&|^eSHx}>u6l8)(FeLcX8rzhtLfcBNGiFS-}}((f2e6C(xhq5'
    't20O4Fgf>G{ys<FYYDSoaVO3u*5sWz(K6{dD*ffLaMNkmE~8SDB66ii&ng-#G*?N4@4O2xmE~xAdv51c#&Op^m!VTrvVZ&5r_;Dy'
    '7U?oNEmB3k8c$B|oxX98hUn16bLy%ZFNybuf37tWTuS3=jr}LVw7f8}a@$r{>*<|)b=Pjz2G4yZSih|B+VH%}Mb&=&xgWjP2V~wd'
    'sPDbu=@lPl3^-wRtn+{n=ZA13Ck1zF+UA4*xXk*=<rf17o^Fg+x><d{keH*Va;-Y*nLvYqak1w~jT>drRHTI38~36+yaO|=C|7<z'
    ')4%vt&hB7B)n7jIA(@i#+~nKtAEr-Adt^uocCNKoOsYmDmA$HOqKawlFA}@-FQ$d9=I4LdbM96XciqazzkbH^JBg_2>gKz#n!Wfr'
    '$EbMZY{|R22}y@Gi^#B*N2xpV^x}tQj>OIJU&;E|eQ1GD=+lwqTuSGmYs}G?Z@u@*VtXO=;mfN-KJCVy%2f{|u6n%nEsJp2{gy|)'
    'O~H6ZwusNgAVKuw&F3+tJwb;R9d5l1&E_8yyJvKnJ$Hiacfb+TL=JKn@3BJae~Fay52POwsa)-IW(az<^@MKlxgf(S=F{4F_Ove!'
    't$khj<S$V4`Nv{=x}E0}s)evKEN9t{`C0VV#xTi}ZV%@fR^AnkZ~Rus?Q#B`$N+sl&&>71KjhX2sl8gv%I;siCD>+?dZX+9<tyu#'
    'o|i{E_(cUz-6tI8wAVCX$)evVUpl;1vfQj=GvXiq%F^+Vbvi|ZB1``G((K8<51r*Te9LFaczQb6-_PXC6K@MNTPA!=ar8+U`xE<3'
    '^NiPV!P1b{^ZK8a<Fd_HN3&>}UKS9}|L&o<SZ$o7_+&Y<Dm#UjwngXHYwuHcA6X07v4}=?e}8jeKWXaZ)jLOxk}X1a25!A($W&1C'
    't|XJ13DT+2i{}-KtsRWuZqs|P{jEmnL1VhaLFI$LMzRw|HdDg1KUupi9ecw%`-a#wcXr+<HobTxes`>3|2F4n)kmW0+Ty9Rk(5eH'
    '9ezAqG%xf6%O#Jobt|ofU#PeFtSaX#{QYQwtxUctKSALo8$Ht9nJ*+;mNrzIo4eY7jvjEjExH-zI3XnEZ-3%~&UKQfCF6A+WQ)Fo'
    'k`K*!uMzi%GZIX$rg=E4s5e+X5q0ehaU$aNsSeHDds<;<FnZU@^=RhZ(|5W;I20Z{qtKK~nvVEnAKqM-%r3=zJh-cvN%=2Re;nTj'
    't;h9zKd#X2>}hOp254RQ?H|<et{_=xU)(mJ+woC*ea=f#c6Y-sLv%Nfzc<Vz(K2Pt0sjNwZw~&2;I9V$kHLQn{6oOs5B&dte;W9!'
    'gTD#*-v@sQ@IL|mdEh?@{$IfVH29Z-zY_R2f<FoP2ZMhb_@4s*KJcFc|8?+p0sl_${|f$l;7<eo=fM9Z`2Pg|OW+?1{>$KxpIG-4'
    '{I7xk9Qa=b|MTGA5B|O2{}%k;fd4S~TY<k2_#1)0HTeGne{%320RKwxzX1L!;QtK#jlo|7{Hefy1N^<gpA!7_!QT%2|AM~^_$Pz^'
    'H27zL{~GwKg8wV<j{$!%@NfB_fAD_}{_f!a3;dnHUl;t%z@HKPOTb?e{3F3X75v4)KMwq}z<&Y!kAS~3_(y}k7x+to{~_@A1pf%|'
    '_XYo5@ZSc1S@1Ui|C`|71O5)+pAG)^z&{uK1HhjH{KvpQ5&WgW|0?(gfj=GiGl0J~_`d-E74R<t|90?y0{&;f{}}k!f<Gzv8-jm4'
    '_;Z852>A1W{}1q|2LCef7X<$s;C}`D%fUYi{0YHd6a4AH|1kJBgTFucJAyw2_~(QFN${5k|5@<w0RJ5D7Xbf{;GY8i-@yMk__u<;'
    'GWf58e-rr6ga1YFR|Nkm@TUd;*WmvM{8_;NJNPGo{~hqR0RLOyuK@mJ;I9Mzyx>0w{(9hF1ODmYe-Qi=z&{N9-N2s}{7u2%2mD9C'
    'zX1G4!M_^(&w~FF_;Z1OAo#O^e>nJm27h7jw*`NG@V5c~8Su9R|4r~e3jU(tKLP&s;C~(b$H9LQ{2zipG58aJzX$j?fWIsF6M=sy'
    '_*a1cUGUEY|1R)<0RD2|{|Wr-z@HiXi@~1>{6By{ANcQpKPUMA2LE^9zYqT1;9n2^?BG8H{_nwG3;cV*{|fl8f<Ha@vx0vU_@{#Z'
    'd+?_Qe`)Y%2LE&5&jJ2s;C~kU&w#%t_&)}JSMWCh|3~0o0sg|^Ukd(j!9N51UBF)!{HMWx5&SK{-x&N)gFg}YtAjr=_^*L~8u<SM'
    '{{`^31^+wXe-r$_g1-XztAM{g_+JNq2Jq(re@5^>2L7Dj?*#s|;LipA^5Fjz{N2Dm5&W-#zX13bgZ~ZiCk6j|;2#M7E8u?-{11XZ'
    'ANZGm|84L;3I3Ac-wys!;9n2^t>AwN{Mr8JAN;w&Ul;s;g1-p(=Y#(X@K*%?ci`^;{$b$11OA7>e-8XVf<GbnFN6OO_+JM9Eb#vT'
    '{yyNZ4E|TazYP4pfj<TK7lD5Q_&*2#An?Bh{`}x?1pX7?e+2x=!M_mvDZ&3C`1gVTEASr#|5M<f2mXh^{}cFs2LE*MrviT#@b?4%'
    '81UZ)|4Q(01b+|k9{~Ru@RtLBFYvz){%zpj1^(;c9}WJ&;6Duh2H?K|{#)R$1ODOQ{|EdVz<(V4|AM~;_>+M@JNVCoe>3=}fd3fy'
    'Yl6QZ_@4*=IPf0@|CiwZ8~m%m{|WeKgMSP7dxO6<_=|%78}Oe3|D)g^3jVLbUk&`Fz`q9k#lSxT{2ze768KAi|1a<#0e@}qUjqMG'
    '@XrPRSn!Vr|9$YU0{>d@j|Be?@TUR)a`5j4{|n%+3jW{0Uk3aMz+Vsizkt6D`0s-M0r1}he<AQc0sbW5UkCoa;BOB8J>WkH{?6cU'
    '3I3hn&kO#U;BN>1R^WdZ{6oP18TcoGzdiUTga2{xX9E9z@Ye$WAK<?S{sG|c5B>$<FAn~W;GYBj?%+=c{)XUh3jQMCF9!Zz;2#M7'
    '-@*SK_>+TwDEQNYKMnXtf&XXl?*so|;GYQoC%}Ic{Dr~43;c_~{~7peg8v=xmj(ZG;C~$ahrs_Y_@{wC9r&k$|0MX|0RKbauL}PA'
    ';NJ-TT;MMO{uAJ@3;y@OzZU!n!2dP)Uj+X-@E-twb@1;6{{Zms1pg1<uK@nd;BN;0i{QTj{#M|h1OC<E-vIue;9my*gy0_y{u$u^'
    '8~ne5e**ZMga0`AyMw<p_zQx61^6d{e-rrkga1G9ulb*U@NWhGO7M>de>L!T1OK1ke+2yNz`qUrSHNE${AIwOAN;$)UkLnj!T%cg'
    '-vWO&@c#n-?ciSp{vO~T0seX5&j|i};4cdPG2nj~{NIBA82DcXe=_hl1%DUtrw0Fd@FxO)XYk(w|L5S(4F2}uzXtyP;Qs^s?ZAHl'
    '{Lg~F1^6?8|1kL91^;j0e;)kl!T&n=uY-RJ_+JHo6Y#$e{+Gbt0sN=HpA-C9z`q>)OTga-{9l2;HTWxn{}T8=1b<)f=K=rs;7<(x'
    'mf-IQ{(r##4EUFVzdrb9gMSwI7l3~c_#1=&GWe%}zYh4H0)GMUj|Be%;C~YQjlh2g{29RC8~kU$Ul06a!Jixax557b_#XuS5%Avx'
    '|4-n54E*1K|19{Yga0o0-v<AW;9m^>l;H0N{x85^68x3GzaISM!2c-t=YxMC_>+P^3HVcizc%<gfqxkIOM(9d@P7*a9pFC*{=DEX'
    '4*sj)uLAy0z&`~1eZYSY{0+e075q<wKL_|zfd4f3hl4*m_y>c(GWf@V|6}mK0{$A{uLb@=;GYcsw&4E={9l5<A^6_}|4i^_{XY#^'
    'bjk'
)
_RAW = zlib.decompress(base64.b85decode(_CONSTANTS_B85))
_PRE, _IV_MAP, _POST = _RAW[:256], _RAW[256:512], _RAW[512:768]
_FIRST, _ROUND, _LAST = _RAW[768:1024], _RAW[1024:1280], _RAW[1280:1536]
_SBOX = _RAW[1536:1792]
_TABLES = tuple(struct.unpack_from("<256I", _RAW, 1792 + 1024 * index) for index in range(4))
del _RAW

# Public production configuration constants from module.a1.<clinit> -> j.t.
_FINGERPRINT_PROTECTED_KEY = "77e8887a0ac9d3cf70842988a86ac2ad1d3548f611e6f04901114f9016bb16703c4d9409ab4faea557ea2620be0260192300dda0bf2ce816955aa8731ebc8f3075f8776071db7903b58e4a9ce0cecb61701c04790229e39139a03e66f3a94b0f593b3635671a3744a4403f0e5a90fd90336bb4151fbdcd81cab5e44f0779516df90de17ad5c9e1089a9dd63534cc40280dd77733884e71dec6ebcaa4e4376f2473ed6393c3dff6cdf1613d7047b42223e5d552a1"
_FINGERPRINT_IV = b"18df3016faf4869c"


def _xor(left: int, right: int, table: bytes) -> int:
    return ((table[(left & 240) | right >> 4] >> 4) << 4) | (table[(left & 15) << 4 | right & 15] >> 4)


def _round_keys(protected_key: str) -> bytes:
    if not isinstance(protected_key, str):
        raise TypeError("protected_key must be a hexadecimal string")
    try:
        encoded = bytes.fromhex(protected_key)
    except ValueError as exc:
        raise ValueError("protected_key is not hexadecimal") from exc
    # Native selector 0x0d identifies LAES-128 decrypt. Other algorithms and
    # key schedules are deliberately not silently interpreted as this one.
    if len(encoded) != 180 or encoded[0] ^ encoded[3] != 0x0D:
        raise ValueError("expected this APK's protected LAES-128 decrypt key")
    return bytes(encoded[index] ^ encoded[index % 3] for index in range(4, len(encoded)))


def _decrypt_block(block: bytes, keys: bytes) -> bytes:
    if len(block) != 16 or len(keys) != 176:
        raise ValueError("invalid LAES block or key schedule")
    state = [_xor(value, key, _FIRST) for value, key in zip(block, keys)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_TABLES[row][state[(4 * column - 3 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = words[0] >> shift & 255
                for row in range(1, 4):
                    value = _xor(value, words[row] >> shift & 255, _ROUND)
                mixed.append(_xor(value, keys[16 * round_index + len(mixed)], _ROUND))
        state = mixed
    return bytes(_xor(_SBOX[state[(index // 4 * 4 - 3 * (index % 4)) % 16]], keys[160 + index], _LAST)
                 for index in range(16))


def decrypt(data: bytes, protected_key: str, iv: bytes, *, unpad: bool = True) -> bytes:
    """Decode com.bangcle.c.a's original-block prefix and validated PKCS#7.

    Java's extra trailing 256 bytes cannot affect the CBC prefix retained by
    its wrapper. unpad=False is for differential analysis of that prefix;
    normal callers should retain the default strict padding validation.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)) or not isinstance(iv, (bytes, bytearray, memoryview)):
        raise TypeError("data and iv must be bytes-like")
    data, iv = bytes(data), bytes(iv)
    if not data or len(data) % 16 or len(iv) != 16:
        raise ValueError("ciphertext must be nonempty and block aligned; IV must be 16 bytes")
    keys = _round_keys(protected_key)
    encoded = data.translate(_PRE)
    previous = iv.translate(_IV_MAP)
    output = bytearray()
    for offset in range(0, len(encoded), 16):
        block = encoded[offset:offset + 16]
        clear = _decrypt_block(block, keys)
        output.extend(left ^ right for left, right in zip(clear, previous))
        previous = block
    result = bytes(output).translate(_POST)
    if not unpad:
        return result
    padding = result[-1]
    if not 0 < padding <= 16 or result[-padding:] != bytes([padding]) * padding:
        raise ValueError("invalid LAES plaintext padding")
    return result[:-padding]


def decrypt_fingerprint_config(raw_base64_response: bytes) -> str:
    """Decode the public /zst/events/p response with APK production constants."""
    if not isinstance(raw_base64_response, (bytes, bytearray, memoryview)):
        raise TypeError("fingerprint response must be bytes-like")
    compact = b"".join(bytes(raw_base64_response).split())
    try:
        ciphertext = base64.b64decode(compact, validate=True)
    except ValueError as exc:
        raise ValueError("fingerprint response is not standard Base64") from exc
    return decrypt(ciphertext, _FINGERPRINT_PROTECTED_KEY, _FINGERPRINT_IV).decode("utf-8")
