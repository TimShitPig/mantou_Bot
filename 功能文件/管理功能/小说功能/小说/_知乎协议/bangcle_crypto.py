"""Pure Python translation of the request crypto in this exact Zhihu 11.13 APK.

The fixed encoded round keys and lookup tables were extracted from the APK's
CryptoUtils.java and libbangcle_crypto_tool.so. They are application constants,
not a user's cookie or device identity. Runtime requires only the standard
library: no APK, native library, emulator, Crypto, or Unicorn is loaded.

This reproduces CryptoUtils.b(byte[]): Java byte permutations, the native
encoded AES-128 block transform, CBC chaining, and PKCS#7 padding. Base64 and
the network signature prefix belong to the caller. See
docs/evidence/bangcle_crypto_static_20261119.json for instruction provenance and
offline comparison against the original ARM64 block/CBC functions.
"""
from __future__ import annotations

import base64
import struct
import zlib


_CONSTANTS_B85 = (
    'c-kG-2Rjgq0)}C;j0nkI$sVCnlvR>hR(6sZ8Of&X*$|l}8QFUaiO5Kjk&&%rr^u+R&U?P+Kit>#ysE9MsVFNiZG7EO|FWvO^4Zg*'
    'C$W!XqEnxzBqzov#1-V_=Vqk8NGmBSF3icw&U|q1enfC!P(W1Vqle+4VIgOw&q$q+I4&+PD<^YW^3+LIW)`MHv~)C_>>O;2hZ*RF'
    '1%(8T9^vK^6Fnxv&&$U{NlrmVOh`m<kc#@ie$ss;+kdzItgZf9`M0~b^Lt}+eRO!_^QYdvp2_ivv7v#%{-uS*`ROlTr+zN~_&zr?'
    '`>nI%{kykK&2PH9K7MF#ZELyX?c?Qo+r`=6*YB>UyN8>Jk+Gq!wvLvW>9wl{diq!F?QYsynp<4I<>=&a!`jA5T~$p*@!WX@%}bXx'
    'l$9=CARr<nCZiyyB-uy0{{S`BK`!niM+Jlgg?adR`9+S2iqX)~9%5o)W~FC1%*e*U&MAIe;)K*0>9Z$KNuHLGla&t$3Ji|8fA2v^'
    'SZMgeN0Cu!FVZt|^YaQav$Jvvi;GI4V;;voNqYJ$E+IZKIpuk3X?a;iO<nD)%Id0@^$o8Z70#biR8dn^zi?4WS>y60&FdECmbN$T'
    '?5%99Z#XzP-qO<1)-^OXGP$C!XK?kJshP9OZC5WJ?>lZD?w)u3eEr`vH@$uLzN53Ht+oBb$FA<FuV1F;7Z;Yk&Cbky|FQhDr?2<Z'
    '=aJ#j{=tEvv5E1?m0zoCf42T^uWxSr-r3vz_oZ!T=(f43N?~niDvjhp;l1=Zy;7Np#1;=ajW8#%gQ;?=EP{oP{#cWleChA3^E+>!'
    '7*5zlGbbxLx}%lnRde#$Eux4`vAm0%UTxJggNAlWvPao|Qnp10Hx&A=oAi8K$gDS2@G)PV6p$rJ;0Vm#==7S1eJQ@EO>QZm5y|X*'
    'tu}M!P&4W1wgj(3)TNlZQIC$DumUcVshd=%IFc3k1IewE#$~D)6q;O%4Y#I=n1rO1u2{H6Cgs(>ADaF3K!p8*ba}!6iS3N(u4j4+'
    '{l35iCztakBGP|*7iv2)47?}znu(S<s&f+Vo#VYJGf--_n9sEp;`L6QF_lct;nk=|(^hx}m(H>!fgE$ZYVT{E=_1js5RYyp)_5Xm'
    'YafHg>?yids)@~0VpdU#&)OGC>a;ZctyU&^Whi18!naFi%<AO_Q`+y+T?()~LJ=Xzt|;F4WQ^QuPJi9Mpfzo+`SwV3x!i&-g|(<^'
    '7>97w0sF)O=}Knh58l~2|E3ImKmY3@UZSnYc^<CGWg)rHwKwi(Yowgl7?R8;M<nd1D96t<v#&imw7$q|MW>&FQ&dh#&)(&JN^W&)'
    '|Lm@Gj16hfZ?Uw?j9$(4OZ{5R`y->Ryfv@#%59E)d)1MbBB{V2m>IBPNo2e*+0y8uX%iPo)XuOdacp$WG}pb7+=+JQq3--yxA<m('
    'zKazFj%4nMOH$#w4C_Uj^?ZF@96r=P5;ax??1IK5-<af7?>wI+@-AR)3B4{qAX=_&{NQ`EFUgQa`3i@6u0e;mkoIx4tRCuDwjv)>'
    'Jpx$f_ojn3=`AWKd*eKKnoqniQI)?U(phHFOQ~M6&GOYPFwULPHgr=cUUmOeqglbp*1_1FU?;XVw-@tNh7HOi+!7u6!>1MFj{Rvc'
    'qL`(R@V4bvIy0Vex0}|WY@T@6Athq0s!LEmOlCP>jdhzU(b`2rz_hgcP@0EiZ;(|y_4a(lM7DzTSFNy4G3R8vH6oUhH<fx^d#bS$'
    'QsyBZa~y<>_mdJYJsfll?~JmwFZuhf`qn9`VWFQyvE*tuWA6Rau&cE&m^dxz!ur{}F>Ze)VbcJ??IKyrUgpUQ;)TSAmec0XoNE*P'
    '^Ga7~^Spz#)*bWN#o$b-Z-U*CPo&E(udzIqa6SC!z=m6@ld&OFzS+L_Vt!mAZ=(B7+N2wigmfI^zfmLKFxMjxcCr8L^B4ZRLHcaX'
    'BhHlDxh)?Qa;_a2Iy&`(qTH0@ifYC6XP<aJt|kb_ht9aaeY#+k_cf*Tdwal2ot|913A@i1O$O@m-&bk&va7rfX6$IwDlTQ681<A{'
    'Zyno8R*!f|&sPxG#r=y;ne6Vgj;}}YgX6C`c~wY97#R<ox_^I#IVtJgL}H@6<fTgnQV$=lUmYBD*>-efe;*#MQPtVm+7T6Xe%;oV'
    'P08MVV4<W$$MNsqLnQCs$sDY%CRDw3tMBfqQx@)2RQ%z?!#sb5gr0=`{AtcZMC8X98`~yIPVOqLre?T#^CnGyOpILny?YmI{{5pB'
    '*U->awzKPhU0YkBXkjsO)4(7(U}8d0==AAAKS{}(-&|bw23T21uYCS|ciG!}t-7(XY%DHL>e&AM{`HlWHMa=~g^8M)B(Dt&_;3>t'
    'cs{;;Tm4y4QRE$2S;t*VOJ<$kUiTqpW|Di8liVLJT!=U#E?)GcurS1vn3#|K(4ktr<>j0&X=$dq^YbMhXU<%gICswEKwI1K4N=j='
    'j6Z)SU!fvh-GwtsO4mv@H+x&opMUhn!GV6y+M2~&OY8a4ojcpV%*_v*&CaG9EiUHD1_%HBnVG5OCMD(Y@Y^@rOM-&awcXv#XCotb'
    '4?TI(%`YvTNmy1!`R?-Nu$;BEK?W9<QrgFlJ6$9stP@>bFLE3{T=(YDBUR@E2ae`%Y)pK2bNe%xnku2-<TRXZY&?}|X!xC;iK#vz'
    'KR>|E%q+%#-@YUJ-oF>WC?@u0-p_CIJQvs8iik*T*_$_AebLdUgZuh~#7>?}+p)2si%Cxpy<ub&CqhEv)g2O|@Uo+$MdjGB*~|R='
    'Kh<vB7$dH!IVdPE|DvX$q59F>+^xW#9?>-cfmE5WuwU{QFKS2i_jB={J)3p-`SbSa7cY!w{ry+7c6W!~1_h}V>g#`HVq>eUXl{P5'
    'KQiL{)!F&CFeT+3`|WMkxZK=_jV&#2$Ub~H*{q-tzL=A9_4>7IPgjo|d3JwjNaXj?qX|J%Q#T@h{IKz+pb)4mFK;L?HC^uE;2^(s'
    '<w|sys%r55ii&;bu3sM?efI3E>8DTL8azDnr5`_bq_3`yawa4+sS67)vBbxJlnV{rGM<?!PI7m@O!fAy^!U@KCn6UXEH$mHdgk)-'
    'u7rI3>hw7!<y3iT=}WEe-!tmk+dnh~1YELMSz#ovt0ODc(_7?{lglHhuP3%PF^OkoXMg?F$45o`%a?*SP0c_y28MD0YHAOY@o`_L'
    '-@iF?uU`GuOG86tySK-XoShv+QB_49>*b}%cktlt=NTFI(sp(}z0lU4p`)d(I<2Uv|6pm!J|!#bzVC?>cA=xAygxiW|9Q#CSUIe('
    'Gf}s;o-rI7bIaS>`b?9Y{I*kF{lUqIh@FO)FB>Q6=?VVv@jad?D9}3|7`Q>%)g^m@oBM~=uU{OW=;$auDl131l97o;-@U77Fg=}Z'
    'siTt=@9V3a>fv#2s<_yw^}z$BqsNculfHhvf0&b#Xp5IO<%EignGY%HG4LM&|5M=44E__~FA4rq;C~hTx558C_*a2{2l%gpzY_Q_'
    'fWIU7lYsw0@K*)@yWsB*{^8*N7yQG(p9lOI!Cw^orNMs_{QJSb9sF&;UmX0E!T&Y*D}w(`@DBigA@KJD|8L+w0RC6Ne;NF%!G8?='
    'kAZ(Z_}>P9BJjTk{@mdI82q1s{~hq(1%Dmz9|He-;Qs;qkAVLZ@b?6NcJS8&|1aRL3;rJ9F9H4sz<&e$Gyd-%{ENW<4EUFTe+&5k'
    '0slSlHwXVE@c#w=X5eoG{<7fz6a3x4{~`Ea0{>d@KMVecz@H!d3Bmsz_~(E>1NhT|zYF*$f<FiNzX5+|@XrVT@8CZO{tDoq4gQ(n'
    'PY?bH;BN>1{@}k4{4aw4Joujn{}u2r1OGno4+eiR@ZSOd81TOV{vzPt4gN2|Uj_UxgTEU16NA4X_}75{Bk&Id|26QJ0e^Y$j{<*Q'
    '@IMUx)8Ib~{#oGv7W@mrp9%acz+WHyzk<Io_}hbj9QZeaKN<Kpga0D<UkCqH@V^iKzrjBU{3F2M8~iK5zX1Gu!2cHbcY*(Y@IMFs'
    'qu_4}{u<z43jXQf&k6qO;Lig7a^P<a{z>3Z1^(mU9|``N;6DfcA>jWR{L8^#3;gTAzX|*;z@Hrai@~1@{0YF{8vI$o|0(!ugMS<N'
    'vw^<=_?v*g6Zq$Xe=qpkf`2mjQ-FUg`167PbMQ|C{}<p-2mYtQ{{i@?fWI&Jhl2kP@b?0L2k@r`e?#!k1AiLu?*#vo;NJlLli>dk'
    '{Aa-bIQUb7{{`^30{>6o{}KFM!9N=O4Zz<L{Nuqt75t~bzZLwCf<Gzv4}<>}_@4lOAMj@c|NG#d1pbNOe+m2_g8v}+JA!{W_;-ST'
    '6!_bMzdiVufd60ce+T~6;C~DJPk}!b_z#1>5cvNDe<JXY1%GnzR|Ef>;2#72_rU)j_-lZ_9r)LRzXkXkfd2&ep9X(P@OJ@!R`CA}'
    '{@&o<2>x;4zaRW7!JiQPo4|hn{0YGSHux8TzbyD$f`2dgGlTym_+J2jaquq$e`4@I1pdq5p9cQ(;C}}E&w+m%_=|%7pa1+X6zPJ$'
    '68LX||9S9t0Do)n*8=}L;BOB8v*5o7{=wj%3I0;x{|)>F!M_{)Bf<X(_)CL-8TelY|26Pu0sqI~F9H6p;C~qWAA$b?@ZSJ`H}Fpd'
    'e<$!a27g2FX9E9x@HYehec=Bd{KdfE5B#~nUj+Q$fPXaj_ksUO@V5c~bnrI<e-iKy0sjv0KL-B%;C}=BYrtO~{2Rc34*Yw-UjY2W'
    '!2crn_k;gg@P7{eFTmd){CB}W2>kWIpAG!+uKFY3?+pHw;J*$2x!~Ud{vW_!0sM2o{~Guo0skTJKMMX+;Qs^sDZsxR{7u211N^Um'
    'zbg1wfd6&ye+K@az@G>FKZ5@%_$PqBF!;xVe<=9RfWJHVzXkuN;J*O=R^Xop{$IgA1^i3F|2z1%gMR?{uYi9Y`0Ihc9QfCRzX|xW'
    'gTD{>e*u3@@Mi#jYVaQi|KH$$75r(ye-He#!M_Upy}<t<_-BCs4)|+>KP~txg8vfuXMz6-@E-+#Pw<xk|8?+h1^+Sd-va++@K*=_'
    '2=IRi{`BC_2mS@%9|-<k;Li>Izrddk{FT9<4E*nc|1|jPfWI&Jdw_p2_&)&u<KX`q{5ip&7yMPgpA`HV!T&z^CxL$=_+JA5hu}X5'
    '{*K@u4*s3s9|iul;BOE9CE))T{NI6pHTd5G|5M;k1^&a}F9iNS!Ji2HW5J&s{MEq!CiusI|2^>k2mTu1ZwLOh;BNu`2H-yd{-?oT'
    '68v4jpB4N+gTFWUH-dj0`0oe*O7JHH|0eJs0Dl7TzYYFH;4cgQmf+tD{><P%3H}$rUmW}k!JioX4}t$O_@{yYJoujh|8wBq2L7Vp'
    '|DS*G*9Cti@ZSXg^Wg6Q{?_2H1^#!y-yHmB!G96_gTX%&{H4JE8~6)?e>eC?g8vinmj?eb@V^ZHYv9iU{*S?50{mUU|1kJJ0{;Wx'
    'zXASk;GYWqPT+40{)XVs1pfKpZwCJR!2dn?i-Er%_;Z232>8DN|7h^<1OJoYZv+16;BN%}B;X$c{vF_d4E*`Q{|5NifWJKWH-P^f'
    '`1gRn0QiT2|3&cc2miC+{~Y{ZfWJTZ?}C32`0Il|8~8Va{|NXygFhwsZ-aj>__u)n2k=(_{~YkY2L4CDe+c}Kg8vlw{{Vjq@Gl2{'
    'Q}E{i|103H3jP(~e;xdvf&VA)=K=qZ;J*s~3E(db{_)@+3jQ<T?+*TN!T%}vFMz)l_~(KDSMW~(|5EV(4*u=n9{~O<;9m#+df+by'
    '{`KH*0{-ma?*sl{z+V&m8Ni<!{KvunH~3!#e;V-L1OIIBuL6HB@IMIt8Q{MI{@UPA3;v4WzXbkS;C}-AN5S6{{AIv@9sFCte+>M$'
    'z&{!M)xkdk{9l4UJ^1s1e*yRhf`1qIbA$gc@TUWRW$-5h|GVHn4gNad?+gAO;9m^>55WI8_`e2!PVnaie--d2ec1G>!@kv~hE$-`'
    ')A>Tlyt2v5nxPHLSM1Rao`L?Pt3M8?n|Et|GEZ_-kjgCm6He?nZ!I;_T|TTGBKzA^W@DSWNIK%MkGv2!ZCx_c!k%j%9S<jAaGI&R'
    'U$#@g%4a@GUK;JPe)Uop9R@qbcIxlr34il?WXX#SR0ary16d@MoUQn5&2yw45AC+D3fv0M60-e7&_bBHyr975tk%CgOm5o2aXNrb'
    'hQ71fGX2~C0FPKpNd'
)
_RAW = zlib.decompress(base64.b85decode(_CONSTANTS_B85))
_PRE = _RAW[:256]
_POST = _RAW[256:512]
_XOR_FIRST = _RAW[512:768]
_XOR_ROUND = _RAW[768:1024]
_XOR_LAST = _RAW[1024:1280]
_SBOX_LAST = _RAW[1280:1536]
_TABLES = tuple(struct.unpack_from("<256I", _RAW, 1536 + index * 1024) for index in range(4))
_ROUND_KEYS = _RAW[5632:5808]
_IV = b"f0551856aa575faa"
del _RAW


def _encoded_xor(left: int, right: int, table: bytes) -> int:
    """The native function combines independently encoded high/low nibbles."""
    return ((table[(left & 0xF0) | (right >> 4)] >> 4) << 4) | (table[((left & 15) << 4) | (right & 15)] >> 4)


def _encrypt_block(block: bytes) -> bytes:
    if len(block) != 16:
        raise ValueError("a block must contain exactly 16 bytes")
    state = [_encoded_xor(value, key, _XOR_FIRST) for value, key in zip(block, _ROUND_KEYS)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_TABLES[row][state[(4 * column + 5 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = (words[0] >> shift) & 255
                for row in range(1, 4):
                    value = _encoded_xor(value, (words[row] >> shift) & 255, _XOR_ROUND)
                mixed.append(_encoded_xor(value, _ROUND_KEYS[16 * round_index + len(mixed)], _XOR_ROUND))
        state = mixed
    return bytes(_encoded_xor(_SBOX_LAST[state[(index % 4 * 5 + index // 4 * 4) % 16]],
                              _ROUND_KEYS[160 + index], _XOR_LAST) for index in range(16))


def encrypt(data: bytes) -> bytes:
    """Reproduce CryptoUtils.b(data), returning raw ciphertext before Base64."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    data = bytes(data)
    padding = 16 - len(data) % 16
    encoded = (data + bytes([padding]) * padding).translate(_PRE)
    previous = _IV.translate(_POST)
    output = bytearray()
    for offset in range(0, len(encoded), 16):
        previous = _encrypt_block(bytes(left ^ right for left, right in zip(encoded[offset:offset + 16], previous)))
        output.extend(previous)
    return bytes(output).translate(_POST)
