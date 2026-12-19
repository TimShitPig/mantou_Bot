"""知乎小说、账号与 App 协议；单文件维护，运行时不读取外部协议源码。"""
from __future__ import annotations


# ===== 知乎协议：aes_cbc =====

"""AES-128/192/256 CBC with no padding, implemented in Python's standard library.

This is separate from the APK's fixed Bangcle byte transform. Callers supply
ordinary AES key/IV bytes and perform any protocol-specific padding outside
this module. No native crypto provider, package, APK or data file is loaded.
The implementation is for protocol interoperability, not a constant-time
cryptographic service for processing attacker-timed operations.
"""
from functools import lru_cache as _知乎_aes_cbc_lru_cache

def _multiply(left: int, right: int) -> int:
    result = 0
    while right:
        if right & 1:
            result ^= left
        left = left << 1 ^ (283 if left & 128 else 0)
        right >>= 1
    return result & 255
_知乎_aes_cbc__multiply = _multiply
del _multiply

def _power(value: int, exponent: int) -> int:
    result = 1
    while exponent:
        if exponent & 1:
            result = _知乎_aes_cbc__multiply(result, value)
        value = _知乎_aes_cbc__multiply(value, value)
        exponent >>= 1
    return result
_知乎_aes_cbc__power = _power
del _power

def _substitution(value: int) -> int:
    inverse = _知乎_aes_cbc__power(value, 254) if value else 0
    result = inverse ^ 99
    for shift in range(1, 5):
        result ^= (inverse << shift | inverse >> 8 - shift) & 255
    return result
_知乎_aes_cbc__substitution = _substitution
del _substitution
_知乎_aes_cbc__SBOX = tuple((_知乎_aes_cbc__substitution(value) for value in range(256)))
_知乎_aes_cbc__INVERSE = tuple((_知乎_aes_cbc__SBOX.index(value) for value in range(256)))

@_知乎_aes_cbc_lru_cache(maxsize=32)
def _round_keys(key: bytes) -> tuple[tuple[int, ...], ...]:
    if len(key) not in (16, 24, 32):
        raise ValueError('AES key must be 16, 24, or 32 bytes')
    count = len(key) // 4
    rounds = count + 6
    words = [list(key[index:index + 4]) for index in range(0, len(key), 4)]
    rcon = 1
    for index in range(count, 4 * (rounds + 1)):
        word = words[-1].copy()
        if index % count == 0:
            word = [_知乎_aes_cbc__SBOX[value] for value in word[1:] + word[:1]]
            word[0] ^= rcon
            rcon = _知乎_aes_cbc__multiply(rcon, 2)
        elif count == 8 and index % count == 4:
            word = [_知乎_aes_cbc__SBOX[value] for value in word]
        words.append([left ^ right for left, right in zip(words[index - count], word)])
    return tuple((tuple((value for word in words[4 * index:4 * index + 4] for value in word)) for index in range(rounds + 1)))
_知乎_aes_cbc__round_keys = _round_keys
del _round_keys

def _add_key(state: list[int], key: tuple[int, ...]) -> list[int]:
    return [left ^ right for left, right in zip(state, key)]
_知乎_aes_cbc__add_key = _add_key
del _add_key

def _mix(state: list[int], inverse: bool=False) -> list[int]:
    output = []
    for offset in range(0, 16, 4):
        column = state[offset:offset + 4]
        if inverse:
            for row in range(4):
                output.append(_知乎_aes_cbc__multiply(column[row], 14) ^ _知乎_aes_cbc__multiply(column[(row + 1) % 4], 11) ^ _知乎_aes_cbc__multiply(column[(row + 2) % 4], 13) ^ _知乎_aes_cbc__multiply(column[(row + 3) % 4], 9))
        else:
            total = column[0] ^ column[1] ^ column[2] ^ column[3]
            output.extend((column[row] ^ total ^ _知乎_aes_cbc__multiply(column[row] ^ column[(row + 1) % 4], 2) for row in range(4)))
    return output
_知乎_aes_cbc__mix = _mix
del _mix

def _encrypt_block(data: bytes, keys: tuple[tuple[int, ...], ...]) -> bytes:
    state = _知乎_aes_cbc__add_key(list(data), keys[0])
    for index in range(1, len(keys)):
        state = [_知乎_aes_cbc__SBOX[value] for value in state]
        state = [state[(position + 4 * (position % 4)) % 16] for position in range(16)]
        if index != len(keys) - 1:
            state = _知乎_aes_cbc__mix(state)
        state = _知乎_aes_cbc__add_key(state, keys[index])
    return bytes(state)
_知乎_aes_cbc__encrypt_block = _encrypt_block
del _encrypt_block

def _decrypt_block(data: bytes, keys: tuple[tuple[int, ...], ...]) -> bytes:
    state = _知乎_aes_cbc__add_key(list(data), keys[-1])
    for index in range(len(keys) - 2, -1, -1):
        state = [state[(position - 4 * (position % 4)) % 16] for position in range(16)]
        state = [_知乎_aes_cbc__INVERSE[value] for value in state]
        state = _知乎_aes_cbc__add_key(state, keys[index])
        if index:
            state = _知乎_aes_cbc__mix(state, inverse=True)
    return bytes(state)
_知乎_aes_cbc__decrypt_block = _decrypt_block
del _decrypt_block

def _arguments(data: bytes, key: bytes, iv: bytes) -> tuple[bytes, tuple, bytes]:
    if not all((isinstance(value, (bytes, bytearray, memoryview)) for value in (data, key, iv))):
        raise TypeError('data, key and iv must be bytes-like')
    data, key, iv = (bytes(data), bytes(key), bytes(iv))
    if len(iv) != 16:
        raise ValueError('AES CBC IV must contain exactly 16 bytes')
    if len(data) % 16:
        raise ValueError('AES CBC NoPadding data must be a multiple of 16 bytes')
    return (data, _知乎_aes_cbc__round_keys(key), iv)
_知乎_aes_cbc__arguments = _arguments
del _arguments

def encrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Encrypt block-aligned bytes with ordinary AES CBC; add no padding."""
    data, keys, previous = _知乎_aes_cbc__arguments(data, key, iv)
    output = bytearray()
    for offset in range(0, len(data), 16):
        block = bytes((left ^ right for left, right in zip(data[offset:offset + 16], previous)))
        previous = _知乎_aes_cbc__encrypt_block(block, keys)
        output.extend(previous)
    return bytes(output)
_知乎_aes_cbc_encrypt_cbc = encrypt_cbc
del encrypt_cbc

def decrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Decrypt block-aligned bytes with ordinary AES CBC; remove no padding."""
    data, keys, previous = _知乎_aes_cbc__arguments(data, key, iv)
    output = bytearray()
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16]
        decoded = _知乎_aes_cbc__decrypt_block(block, keys)
        output.extend((left ^ right for left, right in zip(decoded, previous)))
        previous = block
    return bytes(output)
_知乎_aes_cbc_decrypt_cbc = decrypt_cbc
del decrypt_cbc

# ===== 知乎协议：bangcle_crypto =====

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
import base64 as _知乎_bangcle_crypto_base64
import struct as _知乎_bangcle_crypto_struct
import zlib as _知乎_bangcle_crypto_zlib
_知乎_bangcle_crypto__CONSTANTS_B85 = 'c-kG-2Rjgq0)}C;j0nkI$sVCnlvR>hR(6sZ8Of&X*$|l}8QFUaiO5Kjk&&%rr^u+R&U?P+Kit>#ysE9MsVFNiZG7EO|FWvO^4Zg*C$W!XqEnxzBqzov#1-V_=Vqk8NGmBSF3icw&U|q1enfC!P(W1Vqle+4VIgOw&q$q+I4&+PD<^YW^3+LIW)`MHv~)C_>>O;2hZ*RF1%(8T9^vK^6Fnxv&&$U{NlrmVOh`m<kc#@ie$ss;+kdzItgZf9`M0~b^Lt}+eRO!_^QYdvp2_ivv7v#%{-uS*`ROlTr+zN~_&zr?`>nI%{kykK&2PH9K7MF#ZELyX?c?Qo+r`=6*YB>UyN8>Jk+Gq!wvLvW>9wl{diq!F?QYsynp<4I<>=&a!`jA5T~$p*@!WX@%}bXxl$9=CARr<nCZiyyB-uy0{{S`BK`!niM+Jlgg?adR`9+S2iqX)~9%5o)W~FC1%*e*U&MAIe;)K*0>9Z$KNuHLGla&t$3Ji|8fA2v^SZMgeN0Cu!FVZt|^YaQav$Jvvi;GI4V;;voNqYJ$E+IZKIpuk3X?a;iO<nD)%Id0@^$o8Z70#biR8dn^zi?4WS>y60&FdECmbN$T?5%99Z#XzP-qO<1)-^OXGP$C!XK?kJshP9OZC5WJ?>lZD?w)u3eEr`vH@$uLzN53Ht+oBb$FA<FuV1F;7Z;Yk&Cbky|FQhDr?2<Z=aJ#j{=tEvv5E1?m0zoCf42T^uWxSr-r3vz_oZ!T=(f43N?~niDvjhp;l1=Zy;7Np#1;=ajW8#%gQ;?=EP{oP{#cWleChA3^E+>!7*5zlGbbxLx}%lnRde#$Eux4`vAm0%UTxJggNAlWvPao|Qnp10Hx&A=oAi8K$gDS2@G)PV6p$rJ;0Vm#==7S1eJQ@EO>QZm5y|X*tu}M!P&4W1wgj(3)TNlZQIC$DumUcVshd=%IFc3k1IewE#$~D)6q;O%4Y#I=n1rO1u2{H6Cgs(>ADaF3K!p8*ba}!6iS3N(u4j4+{l35iCztakBGP|*7iv2)47?}znu(S<s&f+Vo#VYJGf--_n9sEp;`L6QF_lct;nk=|(^hx}m(H>!fgE$ZYVT{E=_1js5RYyp)_5XmYafHg>?yids)@~0VpdU#&)OGC>a;ZctyU&^Whi18!naFi%<AO_Q`+y+T?()~LJ=Xzt|;F4WQ^QuPJi9Mpfzo+`SwV3x!i&-g|(<^7>97w0sF)O=}Knh58l~2|E3ImKmY3@UZSnYc^<CGWg)rHwKwi(Yowgl7?R8;M<nd1D96t<v#&imw7$q|MW>&FQ&dh#&)(&JN^W&)|Lm@Gj16hfZ?Uw?j9$(4OZ{5R`y->Ryfv@#%59E)d)1MbBB{V2m>IBPNo2e*+0y8uX%iPo)XuOdacp$WG}pb7+=+JQq3--yxA<m(zKazFj%4nMOH$#w4C_Uj^?ZF@96r=P5;ax??1IK5-<af7?>wI+@-AR)3B4{qAX=_&{NQ`EFUgQa`3i@6u0e;mkoIx4tRCuDwjv)>Jpx$f_ojn3=`AWKd*eKKnoqniQI)?U(phHFOQ~M6&GOYPFwULPHgr=cUUmOeqglbp*1_1FU?;XVw-@tNh7HOi+!7u6!>1MFj{RvcqL`(R@V4bvIy0Vex0}|WY@T@6Athq0s!LEmOlCP>jdhzU(b`2rz_hgcP@0EiZ;(|y_4a(lM7DzTSFNy4G3R8vH6oUhH<fx^d#bS$QsyBZa~y<>_mdJYJsfll?~JmwFZuhf`qn9`VWFQyvE*tuWA6Rau&cE&m^dxz!ur{}F>Ze)VbcJ??IKyrUgpUQ;)TSAmec0XoNE*P^Ga7~^Spz#)*bWN#o$b-Z-U*CPo&E(udzIqa6SC!z=m6@ld&OFzS+L_Vt!mAZ=(B7+N2wigmfI^zfmLKFxMjxcCr8L^B4ZRLHcaXBhHlDxh)?Qa;_a2Iy&`(qTH0@ifYC6XP<aJt|kb_ht9aaeY#+k_cf*Tdwal2ot|913A@i1O$O@m-&bk&va7rfX6$IwDlTQ681<A{Zyno8R*!f|&sPxG#r=y;ne6Vgj;}}YgX6C`c~wY97#R<ox_^I#IVtJgL}H@6<fTgnQV$=lUmYBD*>-efe;*#MQPtVm+7T6Xe%;oVP08MVV4<W$$MNsqLnQCs$sDY%CRDw3tMBfqQx@)2RQ%z?!#sb5gr0=`{AtcZMC8X98`~yIPVOqLre?T#^CnGyOpILny?YmI{{5pB*U->awzKPhU0YkBXkjsO)4(7(U}8d0==AAAKS{}(-&|bw23T21uYCS|ciG!}t-7(XY%DHL>e&AM{`HlWHMa=~g^8M)B(Dt&_;3>tcs{;;Tm4y4QRE$2S;t*VOJ<$kUiTqpW|Di8liVLJT!=U#E?)GcurS1vn3#|K(4ktr<>j0&X=$dq^YbMhXU<%gICswEKwI1K4N=j=j6Z)SU!fvh-GwtsO4mv@H+x&opMUhn!GV6y+M2~&OY8a4ojcpV%*_v*&CaG9EiUHD1_%HBnVG5OCMD(Y@Y^@rOM-&awcXv#XCotb4?TI(%`YvTNmy1!`R?-Nu$;BEK?W9<QrgFlJ6$9stP@>bFLE3{T=(YDBUR@E2ae`%Y)pK2bNe%xnku2-<TRXZY&?}|X!xC;iK#vzKR>|E%q+%#-@YUJ-oF>WC?@u0-p_CIJQvs8iik*T*_$_AebLdUgZuh~#7>?}+p)2si%Cxpy<ub&CqhEv)g2O|@Uo+$MdjGB*~|R=Kh<vB7$dH!IVdPE|DvX$q59F>+^xW#9?>-cfmE5WuwU{QFKS2i_jB={J)3p-`SbSa7cY!w{ry+7c6W!~1_h}V>g#`HVq>eUXl{P5KQiL{)!F&CFeT+3`|WMkxZK=_jV&#2$Ub~H*{q-tzL=A9_4>7IPgjo|d3JwjNaXj?qX|J%Q#T@h{IKz+pb)4mFK;L?HC^uE;2^(s<w|sys%r55ii&;bu3sM?efI3E>8DTL8azDnr5`_bq_3`yawa4+sS67)vBbxJlnV{rGM<?!PI7m@O!fAy^!U@KCn6UXEH$mHdgk)-u7rI3>hw7!<y3iT=}WEe-!tmk+dnh~1YELMSz#ovt0ODc(_7?{lglHhuP3%PF^OkoXMg?F$45o`%a?*SP0c_y28MD0YHAOY@o`_L-@iF?uU`GuOG86tySK-XoShv+QB_49>*b}%cktlt=NTFI(sp(}z0lU4p`)d(I<2Uv|6pm!J|!#bzVC?>cA=xAygxiW|9Q#CSUIe(Gf}s;o-rI7bIaS>`b?9Y{I*kF{lUqIh@FO)FB>Q6=?VVv@jad?D9}3|7`Q>%)g^m@oBM~=uU{OW=;$auDl131l97o;-@U77Fg=}ZsiTt=@9V3a>fv#2s<_yw^}z$BqsNculfHhvf0&b#Xp5IO<%EignGY%HG4LM&|5M=44E__~FA4rq;C~hTx558C_*a2{2l%gpzY_Q_fWIU7lYsw0@K*)@yWsB*{^8*N7yQG(p9lOI!Cw^orNMs_{QJSb9sF&;UmX0E!T&Y*D}w(`@DBigA@KJD|8L+w0RC6Ne;NF%!G8?=kAZ(Z_}>P9BJjTk{@mdI82q1s{~hq(1%Dmz9|He-;Qs;qkAVLZ@b?6NcJS8&|1aRL3;rJ9F9H4sz<&e$Gyd-%{ENW<4EUFTe+&5k0slSlHwXVE@c#w=X5eoG{<7fz6a3x4{~`Ea0{>d@KMVecz@H!d3Bmsz_~(E>1NhT|zYF*$f<FiNzX5+|@XrVT@8CZO{tDoq4gQ(nPY?bH;BN>1{@}k4{4aw4Joujn{}u2r1OGno4+eiR@ZSOd81TOV{vzPt4gN2|Uj_UxgTEU16NA4X_}75{Bk&Id|26QJ0e^Y$j{<*Q@IMUx)8Ib~{#oGv7W@mrp9%acz+WHyzk<Io_}hbj9QZeaKN<Kpga0D<UkCqH@V^iKzrjBU{3F2M8~iK5zX1Gu!2cHbcY*(Y@IMFsqu_4}{u<z43jXQf&k6qO;Lig7a^P<a{z>3Z1^(mU9|``N;6DfcA>jWR{L8^#3;gTAzX|*;z@Hrai@~1@{0YF{8vI$o|0(!ugMS<Nvw^<=_?v*g6Zq$Xe=qpkf`2mjQ-FUg`167PbMQ|C{}<p-2mYtQ{{i@?fWI&Jhl2kP@b?0L2k@r`e?#!k1AiLu?*#vo;NJlLli>dk{Aa-bIQUb7{{`^30{>6o{}KFM!9N=O4Zz<L{Nuqt75t~bzZLwCf<Gzv4}<>}_@4lOAMj@c|NG#d1pbNOe+m2_g8v}+JA!{W_;-ST6!_bMzdiVufd60ce+T~6;C~DJPk}!b_z#1>5cvNDe<JXY1%GnzR|Ef>;2#72_rU)j_-lZ_9r)LRzXkXkfd2&ep9X(P@OJ@!R`CA}{@&o<2>x;4zaRW7!JiQPo4|hn{0YGSHux8TzbyD$f`2dgGlTym_+J2jaquq$e`4@I1pdq5p9cQ(;C}}E&w+m%_=|%7pa1+X6zPJ$68LX||9S9t0Do)n*8=}L;BOB8v*5o7{=wj%3I0;x{|)>F!M_{)Bf<X(_)CL-8TelY|26Pu0sqI~F9H6p;C~qWAA$b?@ZSJ`H}Fpde<$!a27g2FX9E9x@HYehec=Bd{KdfE5B#~nUj+Q$fPXaj_ksUO@V5c~bnrI<e-iKy0sjv0KL-B%;C}=BYrtO~{2Rc34*Yw-UjY2W!2crn_k;gg@P7{eFTmd){CB}W2>kWIpAG!+uKFY3?+pHw;J*$2x!~Ud{vW_!0sM2o{~Guo0skTJKMMX+;Qs^sDZsxR{7u211N^Umzbg1wfd6&ye+K@az@G>FKZ5@%_$PqBF!;xVe<=9RfWJHVzXkuN;J*O=R^Xop{$IgA1^i3F|2z1%gMR?{uYi9Y`0Ihc9QfCRzX|xWgTD{>e*u3@@Mi#jYVaQi|KH$$75r(ye-He#!M_Upy}<t<_-BCs4)|+>KP~txg8vfuXMz6-@E-+#Pw<xk|8?+h1^+Sd-va++@K*=_2=IRi{`BC_2mS@%9|-<k;Li>Izrddk{FT9<4E*nc|1|jPfWI&Jdw_p2_&)&u<KX`q{5ip&7yMPgpA`HV!T&z^CxL$=_+JA5hu}X5{*K@u4*s3s9|iul;BOE9CE))T{NI6pHTd5G|5M;k1^&a}F9iNS!Ji2HW5J&s{MEq!CiusI|2^>k2mTu1ZwLOh;BNu`2H-yd{-?oT68v4jpB4N+gTFWUH-dj0`0oe*O7JHH|0eJs0Dl7TzYYFH;4cgQmf+tD{><P%3H}$rUmW}k!JioX4}t$O_@{yYJoujh|8wBq2L7Vp|DS*G*9Cti@ZSXg^Wg6Q{?_2H1^#!y-yHmB!G96_gTX%&{H4JE8~6)?e>eC?g8vinmj?eb@V^ZHYv9iU{*S?50{mUU|1kJJ0{;WxzXASk;GYWqPT+40{)XVs1pfKpZwCJR!2dn?i-Er%_;Z232>8DN|7h^<1OJoYZv+16;BN%}B;X$c{vF_d4E*`Q{|5NifWJKWH-P^f`1gRn0QiT2|3&cc2miC+{~Y{ZfWJTZ?}C32`0Il|8~8Va{|NXygFhwsZ-aj>__u)n2k=(_{~YkY2L4CDe+c}Kg8vlw{{Vjq@Gl2{Q}E{i|103H3jP(~e;xdvf&VA)=K=qZ;J*s~3E(db{_)@+3jQ<T?+*TN!T%}vFMz)l_~(KDSMW~(|5EV(4*u=n9{~O<;9m#+df+by{`KH*0{-ma?*sl{z+V&m8Ni<!{KvunH~3!#e;V-L1OIIBuL6HB@IMIt8Q{MI{@UPA3;v4WzXbkS;C}-AN5S6{{AIv@9sFCte+>M$z&{!M)xkdk{9l4UJ^1s1e*yRhf`1qIbA$gc@TUWRW$-5h|GVHn4gNad?+gAO;9m^>55WI8_`e2!PVnaie--d2ec1G>!@kv~hE$-`)A>Tlyt2v5nxPHLSM1Rao`L?Pt3M8?n|Et|GEZ_-kjgCm6He?nZ!I;_T|TTGBKzA^W@DSWNIK%MkGv2!ZCx_c!k%j%9S<jAaGI&RU$#@g%4a@GUK;JPe)Uop9R@qbcIxlr34il?WXX#SR0ary16d@MoUQn5&2yw45AC+D3fv0M60-e7&_bBHyr975tk%CgOm5o2aXNrbhQ71fGX2~C0FPKpNd'
_知乎_bangcle_crypto__RAW = _知乎_bangcle_crypto_zlib.decompress(_知乎_bangcle_crypto_base64.b85decode(_知乎_bangcle_crypto__CONSTANTS_B85))
_知乎_bangcle_crypto__PRE = _知乎_bangcle_crypto__RAW[:256]
_知乎_bangcle_crypto__POST = _知乎_bangcle_crypto__RAW[256:512]
_知乎_bangcle_crypto__XOR_FIRST = _知乎_bangcle_crypto__RAW[512:768]
_知乎_bangcle_crypto__XOR_ROUND = _知乎_bangcle_crypto__RAW[768:1024]
_知乎_bangcle_crypto__XOR_LAST = _知乎_bangcle_crypto__RAW[1024:1280]
_知乎_bangcle_crypto__SBOX_LAST = _知乎_bangcle_crypto__RAW[1280:1536]
_知乎_bangcle_crypto__TABLES = tuple((_知乎_bangcle_crypto_struct.unpack_from('<256I', _知乎_bangcle_crypto__RAW, 1536 + index * 1024) for index in range(4)))
_知乎_bangcle_crypto__ROUND_KEYS = _知乎_bangcle_crypto__RAW[5632:5808]
_知乎_bangcle_crypto__IV = b'f0551856aa575faa'
del _知乎_bangcle_crypto__RAW

def _encoded_xor(left: int, right: int, table: bytes) -> int:
    """The native function combines independently encoded high/low nibbles."""
    return table[left & 240 | right >> 4] >> 4 << 4 | table[(left & 15) << 4 | right & 15] >> 4
_知乎_bangcle_crypto__encoded_xor = _encoded_xor
del _encoded_xor

def _encrypt_block(block: bytes) -> bytes:
    if len(block) != 16:
        raise ValueError('a block must contain exactly 16 bytes')
    state = [_知乎_bangcle_crypto__encoded_xor(value, key, _知乎_bangcle_crypto__XOR_FIRST) for value, key in zip(block, _知乎_bangcle_crypto__ROUND_KEYS)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_知乎_bangcle_crypto__TABLES[row][state[(4 * column + 5 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = words[0] >> shift & 255
                for row in range(1, 4):
                    value = _知乎_bangcle_crypto__encoded_xor(value, words[row] >> shift & 255, _知乎_bangcle_crypto__XOR_ROUND)
                mixed.append(_知乎_bangcle_crypto__encoded_xor(value, _知乎_bangcle_crypto__ROUND_KEYS[16 * round_index + len(mixed)], _知乎_bangcle_crypto__XOR_ROUND))
        state = mixed
    return bytes((_知乎_bangcle_crypto__encoded_xor(_知乎_bangcle_crypto__SBOX_LAST[state[(index % 4 * 5 + index // 4 * 4) % 16]], _知乎_bangcle_crypto__ROUND_KEYS[160 + index], _知乎_bangcle_crypto__XOR_LAST) for index in range(16)))
_知乎_bangcle_crypto__encrypt_block = _encrypt_block
del _encrypt_block

def encrypt(data: bytes) -> bytes:
    """Reproduce CryptoUtils.b(data), returning raw ciphertext before Base64."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError('data must be bytes-like')
    data = bytes(data)
    padding = 16 - len(data) % 16
    encoded = (data + bytes([padding]) * padding).translate(_知乎_bangcle_crypto__PRE)
    previous = _知乎_bangcle_crypto__IV.translate(_知乎_bangcle_crypto__POST)
    output = bytearray()
    for offset in range(0, len(encoded), 16):
        previous = _知乎_bangcle_crypto__encrypt_block(bytes((left ^ right for left, right in zip(encoded[offset:offset + 16], previous))))
        output.extend(previous)
    return bytes(output).translate(_知乎_bangcle_crypto__POST)
_知乎_bangcle_crypto_encrypt = encrypt
del encrypt

# ===== 知乎协议：bangcle_decrypt =====

"""Pure Python Bangcle LAES-CBC decrypt used by fingerprint configuration.

The protected key and IV are explicit public protocol inputs. Fixed inverse
tables/permutations come from this APK; runtime reads no APK or native library.
This is distinct from ordinary AES-CBC and from the request encryptor's key.
"""
import base64 as _知乎_bangcle_decrypt_base64
import struct as _知乎_bangcle_decrypt_struct
import zlib as _知乎_bangcle_decrypt_zlib
_知乎_bangcle_decrypt__CONSTANTS_B85 = 'c-rOGcRLUc!^QDrkI2YQvLz#<WUq`8*?SgJgpko7$|ze1QACj~$<8Jt3K_|!te>o8l;_;9<2mo(`^V?H&VhpjghV97q+}H2lvLD*XgIl!bMx@=@(Y|06gnv)EP9xZmY#v}2op0a3mZGf(PLubrz9j#OP!IHIV&rtAg`#TqO7W>eojO4yw(M6or}7*_I8)AI6638z2<z~<%X-<C4D^uLt`ToQ*$#5OKU3|_nRJ`Ubnn`eEt1y-??`;ATa2D@Pm+tp<$20A4fz*M!(3+c$xJo`*qHn+`Rn4f})tX*!U-j2}w^=l2f0hr#&w&EqPm3{_cH6Rb_QeUG0bZ#)hWm)|R&Rj*p#PpSpV{rY5In=4OBVT$o>6`fquq_si$L{;varLnFiAM#sL7|5{sJ-}t?`^=D^$ckkcd{R98c`yH=1IoR7?w!7it=6dbwb!T-ojdLnWs>(Xrx);xDUeLPb<>P(R-P7aVoq)UkzPJ614NZ*nFB#}rTiRHen_8Ih@$mC<adICQIVmc9LO@86gou>*-~mDcYATvT6l9d-rzOuwiHk{`Qjk-Wmywn|%gDfVgzhjsEeHFtqpZwqEORqIW~U~mC;wYoSzh?LIN#db*3wwt)bOdRr@N!Q^W*Q0t<AMx>#P6v_W$nu+1>uyKREEEx9{`V==k@Mp>M;lvR-FrzId5Ym|s-zCMPd9<U#1epuph!Q4!IRkHQ{@mzTYNS6ckGq^{;eZB<2eW#W^hgt(aa*z{-5(^8(MCKIs<%PAY%`G&<5mN$&9tPSgaT3|^p-^()!bL62pbFWz1<miGx|Eqr;w`iW&>W0`&Bx{Q`5k$E2ua25l9LvoTq|<Lx+^gxGB)q5oApJ^6vsx_Y;_d5H;=SvPSq3GZhB6{aj3Ecz)T&?1t~Gqwh+S+p(kd7)V{-_VaOWXb9}c`h^+!HY*r#DGpRUY?gP^Ep#P_FV{XUm$kdAG_ywk>TbvR?2LBVs~00m-Bxmpjh>p4o?$&U@_HfP6My21wcvRw=&S>LOtQgC|8^W~8FN54&xS8-(3A8J@#ir=;mzB$0BDoZ+9UwJ8q!OW{BW1YB}X<}T8^IA%%%Cg(~SXI!GZmXh%bDokUf>-}bR2A<bjqnlL_-0YdT(q4s)oG}m-&e+J7bxz>O+KX7Jass+crDjF*jbQJ-mg?rk8Xx<uxPi#i#X0sCo-&6E0uG}+u_iu(H)j-<KiQv*(GBE6E+>&f(qfvu1SrNV{2KqW=jmksxgG3{^Ex2<*#>0duZqS#Q9v4LN)V5=*+vMcZvsAh&_}ZJabIja*gur<5yOsoM?D&lg*&f7wAg7Dv=^`w|y#){)4%PsXTugO9YvNZbkOeX4`kk3Qr=(d}ZGFC{vd0g`s*XW=?qxQ)iE$=S6j`U*=W?GKlX4SEkCS+H+V9w(rkc)(5S8&vulhE}^}hqP8X4Zo%%Wqp({Tb3Aa0YRI`Vn%P*6!n1N}*tt7L?J3vpLV&!rJxgzRC1qwC=fCr@!`f61MqKk{fno`J$9e+tilqG51@)2}S5>A%ZWNOb+3nVj{7BI!l6-hVGsmNuLn3o3yrhND+_le}eOn+&jWYdfUD%GCo$<8#$yWL--zxrV)H3Q}BMT;*X*cueTG^tSa+796eN{HCrN^k>x%jLUHt#>uWEP5(Gc0o$p^7I_6=Awk^tbcQV5N1q*!;!eXREE%-n?v?RBqvV%cr)l@+#k^X-h4jD;-t*X%og@`!_YapH|tw)ropu=DuN|M2(;mJDrBj+R626yTm!&MtxTl&t5i{lda`_5wn<ewPITL%+HY-t6R!m%#(%XN%XAb!l$U>pF4!?doF+U`0%#$@M>7B-`zt+EYivRzqbFIbIr@>{5JdkbI{-t^|LQL#p)047&u-$f5B92C2m}mmf`xFn>ym{)ph+-^_p9kM5X5Cv$eWTe3jhb(o^~2Y<BM9W6HJ;!grRr7Czhqd$tP#&53*jf0W#1M#-#6gP;6XBYN!{b^Ph@LHz*6P3=#wQbl?b>?<Et_3Sj7P!yyo9BbjcClv1OPx3N4v^71S&3MAat}K${{?HMcrp&)7V@Ll*d@nI{Yq))y>BfNry&|^eSHx}>u6l8)(FeLcX8rzhtLfcBNGiFS-}}((f2e6C(xhq5t20O4Fgf>G{ys<FYYDSoaVO3u*5sWz(K6{dD*ffLaMNkmE~8SDB66ii&ng-#G*?N4@4O2xmE~xAdv51c#&Op^m!VTrvVZ&5r_;Dy7U?oNEmB3k8c$B|oxX98hUn16bLy%ZFNybuf37tWTuS3=jr}LVw7f8}a@$r{>*<|)b=Pjz2G4yZSih|B+VH%}Mb&=&xgWjP2V~wdsPDbu=@lPl3^-wRtn+{n=ZA13Ck1zF+UA4*xXk*=<rf17o^Fg+x><d{keH*Va;-Y*nLvYqak1w~jT>drRHTI38~36+yaO|=C|7<z)4%vt&hB7B)n7jIA(@i#+~nKtAEr-Adt^uocCNKoOsYmDmA$HOqKawlFA}@-FQ$d9=I4LdbM96XciqazzkbH^JBg_2>gKz#n!Wfr$EbMZY{|R22}y@Gi^#B*N2xpV^x}tQj>OIJU&;E|eQ1GD=+lwqTuSGmYs}G?Z@u@*VtXO=;mfN-KJCVy%2f{|u6n%nEsJp2{gy|)O~H6ZwusNgAVKuw&F3+tJwb;R9d5l1&E_8yyJvKnJ$Hiacfb+TL=JKn@3BJae~Fay52POwsa)-IW(az<^@MKlxgf(S=F{4F_Ove!t$khj<S$V4`Nv{=x}E0}s)evKEN9t{`C0VV#xTi}ZV%@fR^AnkZ~Rus?Q#B`$N+sl&&>71KjhX2sl8gv%I;siCD>+?dZX+9<tyu#o|i{E_(cUz-6tI8wAVCX$)evVUpl;1vfQj=GvXiq%F^+Vbvi|ZB1``G((K8<51r*Te9LFaczQb6-_PXC6K@MNTPA!=ar8+U`xE<3^NiPV!P1b{^ZK8a<Fd_HN3&>}UKS9}|L&o<SZ$o7_+&Y<Dm#UjwngXHYwuHcA6X07v4}=?e}8jeKWXaZ)jLOxk}X1a25!A($W&1Ct|XJ13DT+2i{}-KtsRWuZqs|P{jEmnL1VhaLFI$LMzRw|HdDg1KUupi9ecw%`-a#wcXr+<HobTxes`>3|2F4n)kmW0+Ty9Rk(5eH9ezAqG%xf6%O#Jobt|ofU#PeFtSaX#{QYQwtxUctKSALo8$Ht9nJ*+;mNrzIo4eY7jvjEjExH-zI3XnEZ-3%~&UKQfCF6A+WQ)Fok`K*!uMzi%GZIX$rg=E4s5e+X5q0ehaU$aNsSeHDds<;<FnZU@^=RhZ(|5W;I20Z{qtKK~nvVEnAKqM-%r3=zJh-cvN%=2Re;nTjt;h9zKd#X2>}hOp254RQ?H|<et{_=xU)(mJ+woC*ea=f#c6Y-sLv%Nfzc<Vz(K2Pt0sjNwZw~&2;I9V$kHLQn{6oOs5B&dte;W9!gTD#*-v@sQ@IL|mdEh?@{$IfVH29Z-zY_R2f<FoP2ZMhb_@4s*KJcFc|8?+p0sl_${|f$l;7<eo=fM9Z`2Pg|OW+?1{>$KxpIG-4{I7xk9Qa=b|MTGA5B|O2{}%k;fd4S~TY<k2_#1)0HTeGne{%320RKwxzX1L!;QtK#jlo|7{Hefy1N^<gpA!7_!QT%2|AM~^_$Pz^H27zL{~GwKg8wV<j{$!%@NfB_fAD_}{_f!a3;dnHUl;t%z@HKPOTb?e{3F3X75v4)KMwq}z<&Y!kAS~3_(y}k7x+to{~_@A1pf%|_XYo5@ZSc1S@1Ui|C`|71O5)+pAG)^z&{uK1HhjH{KvpQ5&WgW|0?(gfj=GiGl0J~_`d-E74R<t|90?y0{&;f{}}k!f<Gzv8-jm4_;Z852>A1W{}1q|2LCef7X<$s;C}`D%fUYi{0YHd6a4AH|1kJBgTFucJAyw2_~(QFN${5k|5@<w0RJ5D7Xbf{;GY8i-@yMk__u<;GWf58e-rr6ga1YFR|Nkm@TUd;*WmvM{8_;NJNPGo{~hqR0RLOyuK@mJ;I9Mzyx>0w{(9hF1ODmYe-Qi=z&{N9-N2s}{7u2%2mD9CzX1G4!M_^(&w~FF_;Z1OAo#O^e>nJm27h7jw*`NG@V5c~8Su9R|4r~e3jU(tKLP&s;C~(b$H9LQ{2zipG58aJzX$j?fWIsF6M=sy_*a1cUGUEY|1R)<0RD2|{|Wr-z@HiXi@~1>{6By{ANcQpKPUMA2LE^9zYqT1;9n2^?BG8H{_nwG3;cV*{|fl8f<Ha@vx0vU_@{#Zd+?_Qe`)Y%2LE&5&jJ2s;C~kU&w#%t_&)}JSMWCh|3~0o0sg|^Ukd(j!9N51UBF)!{HMWx5&SK{-x&N)gFg}YtAjr=_^*L~8u<SM{{`^31^+wXe-r$_g1-XztAM{g_+JNq2Jq(re@5^>2L7Dj?*#s|;LipA^5Fjz{N2Dm5&W-#zX13bgZ~ZiCk6j|;2#M7E8u?-{11XZANZGm|84L;3I3Ac-wys!;9n2^t>AwN{Mr8JAN;w&Ul;s;g1-p(=Y#(X@K*%?ci`^;{$b$11OA7>e-8XVf<GbnFN6OO_+JM9Eb#vT{yyNZ4E|TazYP4pfj<TK7lD5Q_&*2#An?Bh{`}x?1pX7?e+2x=!M_mvDZ&3C`1gVTEASr#|5M<f2mXh^{}cFs2LE*MrviT#@b?4%81UZ)|4Q(01b+|k9{~Ru@RtLBFYvz){%zpj1^(;c9}WJ&;6Duh2H?K|{#)R$1ODOQ{|EdVz<(V4|AM~;_>+M@JNVCoe>3=}fd3fyYl6QZ_@4*=IPf0@|CiwZ8~m%m{|WeKgMSP7dxO6<_=|%78}Oe3|D)g^3jVLbUk&`Fz`q9k#lSxT{2ze768KAi|1a<#0e@}qUjqMG@XrPRSn!Vr|9$YU0{>d@j|Be?@TUR)a`5j4{|n%+3jW{0Uk3aMz+Vsizkt6D`0s-M0r1}he<AQc0sbW5UkCoa;BOB8J>WkH{?6cU3I3hn&kO#U;BN>1R^WdZ{6oP18TcoGzdiUTga2{xX9E9z@Ye$WAK<?S{sG|c5B>$<FAn~W;GYBj?%+=c{)XUh3jQMCF9!Zz;2#M7-@*SK_>+TwDEQNYKMnXtf&XXl?*so|;GYQoC%}Ic{Dr~43;c_~{~7peg8v=xmj(ZG;C~$ahrs_Y_@{wC9r&k$|0MX|0RKbauL}PA;NJ-TT;MMO{uAJ@3;y@OzZU!n!2dP)Uj+X-@E-twb@1;6{{Zms1pg1<uK@nd;BN;0i{QTj{#M|h1OC<E-vIue;9my*gy0_y{u$u^8~ne5e**ZMga0`AyMw<p_zQx61^6d{e-rrkga1G9ulb*U@NWhGO7M>de>L!T1OK1ke+2yNz`qUrSHNE${AIwOAN;$)UkLnj!T%cg-vWO&@c#n-?ciSp{vO~T0seX5&j|i};4cdPG2nj~{NIBA82DcXe=_hl1%DUtrw0Fd@FxO)XYk(w|L5S(4F2}uzXtyP;Qs^s?ZAHl{Lg~F1^6?8|1kL91^;j0e;)kl!T&n=uY-RJ_+JHo6Y#$e{+Gbt0sN=HpA-C9z`q>)OTga-{9l2;HTWxn{}T8=1b<)f=K=rs;7<(xmf-IQ{(r##4EUFVzdrb9gMSwI7l3~c_#1=&GWe%}zYh4H0)GMUj|Be%;C~YQjlh2g{29RC8~kU$Ul06a!Jixax557b_#XuS5%Avx|4-n54E*1K|19{Yga0o0-v<AW;9m^>l;H0N{x85^68x3GzaISM!2c-t=YxMC_>+P^3HVcizc%<gfqxkIOM(9d@P7*a9pFC*{=DEX4*sj)uLAy0z&`~1eZYSY{0+e075q<wKL_|zfd4f3hl4*m_y>c(GWf@V|6}mK0{$A{uLb@=;GYcsw&4E={9l5<A^6_}|4i^_{XY#^bjk'
_知乎_bangcle_decrypt__RAW = _知乎_bangcle_decrypt_zlib.decompress(_知乎_bangcle_decrypt_base64.b85decode(_知乎_bangcle_decrypt__CONSTANTS_B85))
_知乎_bangcle_decrypt__PRE, _知乎_bangcle_decrypt__IV_MAP, _知乎_bangcle_decrypt__POST = (_知乎_bangcle_decrypt__RAW[:256], _知乎_bangcle_decrypt__RAW[256:512], _知乎_bangcle_decrypt__RAW[512:768])
_知乎_bangcle_decrypt__FIRST, _知乎_bangcle_decrypt__ROUND, _知乎_bangcle_decrypt__LAST = (_知乎_bangcle_decrypt__RAW[768:1024], _知乎_bangcle_decrypt__RAW[1024:1280], _知乎_bangcle_decrypt__RAW[1280:1536])
_知乎_bangcle_decrypt__SBOX = _知乎_bangcle_decrypt__RAW[1536:1792]
_知乎_bangcle_decrypt__TABLES = tuple((_知乎_bangcle_decrypt_struct.unpack_from('<256I', _知乎_bangcle_decrypt__RAW, 1792 + 1024 * index) for index in range(4)))
del _知乎_bangcle_decrypt__RAW
_知乎_bangcle_decrypt__FINGERPRINT_PROTECTED_KEY = '77e8887a0ac9d3cf70842988a86ac2ad1d3548f611e6f04901114f9016bb16703c4d9409ab4faea557ea2620be0260192300dda0bf2ce816955aa8731ebc8f3075f8776071db7903b58e4a9ce0cecb61701c04790229e39139a03e66f3a94b0f593b3635671a3744a4403f0e5a90fd90336bb4151fbdcd81cab5e44f0779516df90de17ad5c9e1089a9dd63534cc40280dd77733884e71dec6ebcaa4e4376f2473ed6393c3dff6cdf1613d7047b42223e5d552a1'
_知乎_bangcle_decrypt__FINGERPRINT_IV = b'18df3016faf4869c'

def _xor(left: int, right: int, table: bytes) -> int:
    return table[left & 240 | right >> 4] >> 4 << 4 | table[(left & 15) << 4 | right & 15] >> 4
_知乎_bangcle_decrypt__xor = _xor
del _xor

def _round_keys(protected_key: str) -> bytes:
    if not isinstance(protected_key, str):
        raise TypeError('protected_key must be a hexadecimal string')
    try:
        encoded = bytes.fromhex(protected_key)
    except ValueError as exc:
        raise ValueError('protected_key is not hexadecimal') from exc
    if len(encoded) != 180 or encoded[0] ^ encoded[3] != 13:
        raise ValueError("expected this APK's protected LAES-128 decrypt key")
    return bytes((encoded[index] ^ encoded[index % 3] for index in range(4, len(encoded))))
_知乎_bangcle_decrypt__round_keys = _round_keys
del _round_keys

def _decrypt_block(block: bytes, keys: bytes) -> bytes:
    if len(block) != 16 or len(keys) != 176:
        raise ValueError('invalid LAES block or key schedule')
    state = [_知乎_bangcle_decrypt__xor(value, key, _知乎_bangcle_decrypt__FIRST) for value, key in zip(block, keys)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_知乎_bangcle_decrypt__TABLES[row][state[(4 * column - 3 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = words[0] >> shift & 255
                for row in range(1, 4):
                    value = _知乎_bangcle_decrypt__xor(value, words[row] >> shift & 255, _知乎_bangcle_decrypt__ROUND)
                mixed.append(_知乎_bangcle_decrypt__xor(value, keys[16 * round_index + len(mixed)], _知乎_bangcle_decrypt__ROUND))
        state = mixed
    return bytes((_知乎_bangcle_decrypt__xor(_知乎_bangcle_decrypt__SBOX[state[(index // 4 * 4 - 3 * (index % 4)) % 16]], keys[160 + index], _知乎_bangcle_decrypt__LAST) for index in range(16)))
_知乎_bangcle_decrypt__decrypt_block = _decrypt_block
del _decrypt_block

def decrypt(data: bytes, protected_key: str, iv: bytes, *, unpad: bool=True) -> bytes:
    """Decode com.bangcle.c.a's original-block prefix and validated PKCS#7.

    Java's extra trailing 256 bytes cannot affect the CBC prefix retained by
    its wrapper. unpad=False is for differential analysis of that prefix;
    normal callers should retain the default strict padding validation.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)) or not isinstance(iv, (bytes, bytearray, memoryview)):
        raise TypeError('data and iv must be bytes-like')
    data, iv = (bytes(data), bytes(iv))
    if not data or len(data) % 16 or len(iv) != 16:
        raise ValueError('ciphertext must be nonempty and block aligned; IV must be 16 bytes')
    keys = _知乎_bangcle_decrypt__round_keys(protected_key)
    encoded = data.translate(_知乎_bangcle_decrypt__PRE)
    previous = iv.translate(_知乎_bangcle_decrypt__IV_MAP)
    output = bytearray()
    for offset in range(0, len(encoded), 16):
        block = encoded[offset:offset + 16]
        clear = _知乎_bangcle_decrypt__decrypt_block(block, keys)
        output.extend((left ^ right for left, right in zip(clear, previous)))
        previous = block
    result = bytes(output).translate(_知乎_bangcle_decrypt__POST)
    if not unpad:
        return result
    padding = result[-1]
    if not 0 < padding <= 16 or result[-padding:] != bytes([padding]) * padding:
        raise ValueError('invalid LAES plaintext padding')
    return result[:-padding]
_知乎_bangcle_decrypt_decrypt = decrypt
del decrypt

def decrypt_fingerprint_config(raw_base64_response: bytes) -> str:
    """Decode the public /zst/events/p response with APK production constants."""
    if not isinstance(raw_base64_response, (bytes, bytearray, memoryview)):
        raise TypeError('fingerprint response must be bytes-like')
    compact = b''.join(bytes(raw_base64_response).split())
    try:
        ciphertext = _知乎_bangcle_decrypt_base64.b64decode(compact, validate=True)
    except ValueError as exc:
        raise ValueError('fingerprint response is not standard Base64') from exc
    return _知乎_bangcle_decrypt_decrypt(ciphertext, _知乎_bangcle_decrypt__FINGERPRINT_PROTECTED_KEY, _知乎_bangcle_decrypt__FINGERPRINT_IV).decode('utf-8')
_知乎_bangcle_decrypt_decrypt_fingerprint_config = decrypt_fingerprint_config
del decrypt_fingerprint_config

# ===== 知乎协议：cloudid_signature =====

"""CloudID request signature translated from this APK's small native libraries.

The Android Java caller normalizes null strings to "" before the seven-string
native call. Its normal non-null udid branch concatenates app_id, version,
the already encoded form body, udid, and timestamp, without separators. The
third (backup_udid) argument is not used in that branch. No hardware/device property,
APK, native code, or stored session is accessed by this implementation.
"""
import hashlib as _知乎_cloudid_signature_hashlib
import hmac as _知乎_cloudid_signature_hmac

def _jni_utf8(value: str) -> bytes:
    """JNI GetStringUTFChars uses modified UTF-8, including NUL/surrogates."""
    if not isinstance(value, str):
        raise TypeError('CloudID signature arguments must be strings')
    units = value.encode('utf-16-be', 'surrogatepass')
    output = bytearray()
    for index in range(0, len(units), 2):
        unit = units[index] << 8 | units[index + 1]
        if 0 < unit < 128:
            output.append(unit)
        elif unit < 2048:
            output.extend((192 | unit >> 6, 128 | unit & 63))
        else:
            output.extend((224 | unit >> 12, 128 | unit >> 6 & 63, 128 | unit & 63))
    return bytes(output)
_知乎_cloudid_signature__jni_utf8 = _jni_utf8
del _jni_utf8

def sign(sign_version: str, udid: str, backup_udid: str, form_body: str, app_id: str, request_timestamp: str, secure_key: str) -> str:
    """Reproduce CloudIDHelper.encrypt's Java-normalized seven-string call.

    form_body must be exactly the OkHttp-encoded form text sent over the wire,
    including its original order. secure_key is supplied by the caller; this
    function does not obtain, invent, persist, or log a device/session key.
    """
    for value in (sign_version, udid, backup_udid, form_body, app_id, request_timestamp, secure_key):
        if not isinstance(value, str):
            raise TypeError('CloudID signature arguments must be strings')
    data = _知乎_cloudid_signature__jni_utf8(app_id + sign_version + form_body + udid + request_timestamp)
    return _知乎_cloudid_signature_hmac.new(_知乎_cloudid_signature__jni_utf8(secure_key), data, _知乎_cloudid_signature_hashlib.sha1).hexdigest()
_知乎_cloudid_signature_sign = sign
del sign

# ===== 知乎协议：app_profile =====

"""Public reference-client metadata for the APK version analyzed in this project.

These are source constants, not a runtime hardware/device lookup. No account,
Cookie, UDID, MS-ID or fingerprint token is embedded here.
"""
import re as _知乎_app_profile_re
import time as _知乎_app_profile_time
from collections.abc import Mapping as _知乎_app_profile_Mapping
_知乎_app_profile_APP_VERSION = '11.17.0'
_知乎_app_profile_APP_VERSION_CODE = '41695'
_知乎_app_profile_API_VERSION = '3.0.93'
_知乎_app_profile_APP_ID = '1355'
_知乎_app_profile_PLATFORM_ID = '12'
_知乎_app_profile_APP_BUNDLE_ID = 'com.zhihu.android'
_知乎_app_profile_APP_CHANNEL = 'minor'
_知乎_app_profile_REQUEST_SIGNAL_HEADER_NAMES = ('ssidkey', 'bssidkey', 'longitude', 'latitude', 'oaid')

def raw_timezone_offset_seconds() -> int:
    """Host raw offset in seconds east of UTC, matching both SDK fields.

    This excludes daylight-saving adjustment and does not collect an Android
    timezone. Callers with explicit device_info keep control of their values.
    """
    return -_知乎_app_profile_time.timezone
_知乎_app_profile_raw_timezone_offset_seconds = raw_timezone_offset_seconds
del raw_timezone_offset_seconds

def validate_timezone_offset_seconds(value) -> int:
    """Validate an explicit integer timezone offset, measured in seconds."""
    if type(value) is not int:
        raise TypeError('timezone offset must be an integer number of seconds')
    if not -(1 << 31) <= value < 1 << 31:
        raise ValueError('timezone offset is outside the Java int range')
    return value
_知乎_app_profile_validate_timezone_offset_seconds = validate_timezone_offset_seconds
del validate_timezone_offset_seconds

def software_build_code(headers: _知乎_app_profile_Mapping[str, str]) -> str:
    """Read a declared numeric VersionCode; build type 'release' is separate."""
    za = None
    for name, value in headers.items():
        if name.lower() == 'x-app-za':
            za = value
    codes = [value for part in (za or '').split('&') for key, separator, value in [part.partition('=')] if separator and key == 'VersionCode']
    if len(codes) == 1 and _知乎_app_profile_re.fullmatch('[0-9]{1,10}', codes[0]):
        return codes[0]
    return _知乎_app_profile_APP_VERSION_CODE
_知乎_app_profile_software_build_code = software_build_code
del software_build_code
_知乎_app_profile_USER_AGENT = f'com.zhihu.android/Futureve/{_知乎_app_profile_APP_VERSION} Mozilla/5.0 (Linux; Android 15; SM-A5560 Build/V417IR; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/110.0.5481.154 Mobile Safari/537.36'

def reference_headers() -> dict[str, str]:
    return {**dict.fromkeys(_知乎_app_profile_REQUEST_SIGNAL_HEADER_NAMES, ''), 'Accept': 'application/json', 'User-Agent': _知乎_app_profile_USER_AGENT, 'x-api-version': _知乎_app_profile_API_VERSION, 'x-app-version': _知乎_app_profile_APP_VERSION, 'x-app-bundleid': _知乎_app_profile_APP_BUNDLE_ID, 'x-app-build': 'release', 'x-app-flavor': _知乎_app_profile_APP_CHANNEL, 'x-network-type': 'WiFi', 'x-app-za': f'OS=Android&Release=15&Model=SM-A5560&VersionName={_知乎_app_profile_APP_VERSION}&VersionCode={_知乎_app_profile_APP_VERSION_CODE}&Product={_知乎_app_profile_APP_BUNDLE_ID}&Width=720&Height=1280&Installer=Market&DeviceType=AndroidPhone&Brand=Samsung'}
_知乎_app_profile_reference_headers = reference_headers
del reference_headers

# ===== 知乎协议：runtime_app_metadata =====

"""Unpatched 11.17 mj.a metadata and direct module.h header observations.

Class-initializer values are explicit snapshots, not measurements of this host.
The default form encoder models Android's UTF-8 URLEncoder one-argument path.
Android configuration, Build values and module.h getters remain explicit inputs.
"""

def java_form_urlencode(value: str) -> str:
    """Java form encoding: UTF-16 pairs, '?' replacement and uppercase %XX.

    Java's safe set includes '*' but excludes '~'; spaces become '+'. Valid
    surrogate pairs supplied as Python code units are combined before UTF-8.
    Isolated surrogate code units use the Java UTF-8 encoder replacement '?'.
    None is an invalid null receiver/input, not the literal string 'null'.
    """
    if not isinstance(value, str):
        raise TypeError('URLEncoder input must be a nonnull string')
    safe = b'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-*_'
    result = []
    index = 0
    while index < len(value):
        code = ord(value[index])
        index += 1
        if 55296 <= code <= 56319:
            if index < len(value) and 56320 <= ord(value[index]) <= 57343:
                code = 65536 + (code - 55296 << 10) + ord(value[index]) - 56320
                index += 1
            else:
                code = 63
        elif 56320 <= code <= 57343:
            code = 63
        for byte in chr(code).encode('utf-8'):
            result.append(chr(byte) if byte in safe else '+' if byte == 32 else '%' + format(byte, '02X'))
    return ''.join(result)
_知乎_runtime_app_metadata_java_form_urlencode = java_form_urlencode
del java_form_urlencode

def _java_string(value):
    if value is not None and (not isinstance(value, str)):
        raise TypeError('metadata string observation must be str or None')
    return 'null' if value is None else value
_知乎_runtime_app_metadata__java_string = _java_string
del _java_string

class AppMetadataProvider:
    """mj.a.a/g/b/d and module.h APPLICATION_ID/CHANNEL, evaluated lazily.

    version_name/code, width/height and installer represent mj.a's initialized
    static fields. device_type and api_version_default are the original default
    static literals unless an explicit observed state is supplied. Build reads
    are fresh on each uncached ZA construction; ZA is published only at the end.
    bundle_id_provider/flavor_provider perform fresh direct h getter observations
    and are deliberately independent of the mj.a application-id snapshot.

    extra_string_provider(key, default) models fresh EXTRAS/getString access.
    build_string_provider(key) accepts release/model/brand. form_encode_provider
    may bind the original standard-library observation/exception boundary; None
    selects the recovered UTF-8 form encoder. No getter catches exceptions.
    """

    def __init__(self, *, extra_string_provider, build_string_provider, version_name, version_code, screen_width, screen_height, installer, bundle_id_provider, flavor_provider, api_version_default='3.0.93', device_type='AndroidPhone', app_za_cached=None, form_encode_provider=None):
        for name, callback in (('extra_string_provider', extra_string_provider), ('build_string_provider', build_string_provider), ('bundle_id_provider', bundle_id_provider), ('flavor_provider', flavor_provider)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        if form_encode_provider is not None and (not callable(form_encode_provider)):
            raise TypeError('form_encode_provider must be callable or None')
        for name, value in (('version_name', version_name), ('installer', installer), ('api_version_default', api_version_default), ('device_type', device_type), ('app_za_cached', app_za_cached)):
            if value is not None and (not isinstance(value, str)):
                raise TypeError(name + ' must be a string or None')
        for name, value in (('version_code', version_code), ('screen_width', screen_width), ('screen_height', screen_height)):
            if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
                raise ValueError(name + ' must be a Java signed int')
        self.version_name, self.version_code = (version_name, version_code)
        self.screen_width, self.screen_height = (screen_width, screen_height)
        self.installer, self.device_type = (installer, device_type)
        self.api_version_default, self.app_za_cached = (api_version_default, app_za_cached)
        self._extra, self._build = (extra_string_provider, build_string_provider)
        self._bundle, self._flavor = (bundle_id_provider, flavor_provider)
        self._encode = form_encode_provider if form_encode_provider is not None else _知乎_runtime_app_metadata_java_form_urlencode

    def api_version(self) -> str | None:
        return self._extra('extra_x_api_version', self.api_version_default)

    def app_version(self) -> str | None:
        return self.version_name

    def app_build(self) -> str:
        return 'release'

    def bundle_id(self) -> str | None:
        return self._bundle()

    def flavor(self) -> str | None:
        return self._flavor()

    def app_za(self) -> str:
        if self.app_za_cached is not None:
            return self.app_za_cached
        parts = ['OS=', _知乎_runtime_app_metadata__java_string(self._encode('Android')), '&Release=', _知乎_runtime_app_metadata__java_string(self._encode(self._build('release'))), '&Model=', _知乎_runtime_app_metadata__java_string(self._encode(self._build('model'))), '&VersionName=', _知乎_runtime_app_metadata__java_string(self._encode(self.version_name)), '&VersionCode=', str(self.version_code), '&Product=com.zhihu.android&Width=', str(self.screen_width), '&Height=', str(self.screen_height), '&Installer=', _知乎_runtime_app_metadata__java_string(self._encode(self.installer)), '&DeviceType=', _知乎_runtime_app_metadata__java_string(self.device_type), '&Brand=', _知乎_runtime_app_metadata__java_string(self._encode(self._build('brand')))]
        self.app_za_cached = ''.join(parts)
        return self.app_za_cached

    def __repr__(self):
        return 'AppMetadataProvider(has_za_cache=' + str(self.app_za_cached is not None) + ')'
_知乎_runtime_app_metadata_AppMetadataProvider = AppMetadataProvider
del AppMetadataProvider

# ===== 知乎协议：runtime_device_info =====

"""Source-ordered cached x-at-df-if reads over explicit Android adapters.

This reads an already supplied encrypted cache snapshot. It does not collect
device information, construct payloads or infer a remote URL configuration.
"""
from dataclasses import dataclass as _知乎_runtime_device_info_dataclass, field as _知乎_runtime_device_info_field

class NullDeviceInfoStateError(RuntimeError):
    """Original device.e.f result is null at the d() invocation boundary."""
_知乎_runtime_device_info_NullDeviceInfoStateError = NullDeviceInfoStateError
del NullDeviceInfoStateError

class NullAtomicReferenceError(RuntimeError):
    """Original device.e.f instance field is null before AtomicReference.get."""
_知乎_runtime_device_info_NullAtomicReferenceError = NullAtomicReferenceError
del NullAtomicReferenceError

class InvalidDeviceSnapshotError(TypeError):
    """Original AtomicReference result fails its String check-cast."""
_知乎_runtime_device_info_InvalidDeviceSnapshotError = InvalidDeviceSnapshotError
del InvalidDeviceSnapshotError

class NullDeviceBytesError(RuntimeError):
    """Explicit getBytes adapter returned null before array-length."""
_知乎_runtime_device_info_NullDeviceBytesError = NullDeviceBytesError
del NullDeviceBytesError

@_知乎_runtime_device_info_dataclass
class DeviceInfoState:
    """Opaque instance f:AtomicReference observation; no cache initialization."""
    atomic_reference: object = _知乎_runtime_device_info_field(default=None, repr=False)
_知乎_runtime_device_info_DeviceInfoState = DeviceInfoState
del DeviceInfoState

def android_utf8_bytes(value: str) -> bytes:
    """Android UTF-8 String encoding, combining UTF-16 pairs, replacing lone units.

    The replacement byte for a malformed surrogate is '?' (0x3f). A valid
    supplied high/low pair first becomes one scalar, not two replacements.
    """
    if not isinstance(value, str):
        raise TypeError('UTF8 input must be nonnull text')
    text = str.encode(value, 'utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
    return text.encode('utf-8', 'replace')
_知乎_runtime_device_info_android_utf8_bytes = android_utf8_bytes
del android_utf8_bytes

def _limit_message(length, limit):
    return '数据大小超过限制: %d bytes > %d bytes，返回空字符串' % (length, limit)
_知乎_runtime_device_info__limit_message = _limit_message
del _limit_message

class CachedDeviceInfoProvider:
    """device.e.f/d/e$b.a default branch, with exactly one AtomicReference get.

    holder_provider() supplies DeviceInfoState or None. snapshot_provider(ref)
    models AtomicReference.get and returns raw text/None. logger(level,tag,text)
    models app.j.e or app.j.j; its result is ignored. utf8_encoder(text) can bind
    Android getBytes; limit_message_formatter(length,limit) can bind the exact
    Android String.format locale. Defaults use Android UTF8 and ASCII decimals.
    No exception is caught, and no output is cached or reread within a call.
    """

    def __init__(self, *, holder_provider, snapshot_provider, logger, utf8_encoder=None, limit_message_formatter=None):
        for name, callback in (('holder_provider', holder_provider), ('snapshot_provider', snapshot_provider), ('logger', logger)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        for name, callback in (('utf8_encoder', utf8_encoder), ('limit_message_formatter', limit_message_formatter)):
            if callback is not None and (not callable(callback)):
                raise TypeError(name + ' must be callable or None')
        self._holder = holder_provider
        self._snapshot = snapshot_provider
        self._logger = logger
        self._encode = _知乎_runtime_device_info_android_utf8_bytes if utf8_encoder is None else utf8_encoder
        self._format_limit = _知乎_runtime_device_info__limit_message if limit_message_formatter is None else limit_message_formatter

    def get(self) -> str:
        state = self._holder()
        if state is None:
            raise _知乎_runtime_device_info_NullDeviceInfoStateError('device info holder is null')
        if not isinstance(state, _知乎_runtime_device_info_DeviceInfoState):
            raise TypeError('holder_provider must return DeviceInfoState or None')
        reference = state.atomic_reference
        if reference is None:
            raise _知乎_runtime_device_info_NullAtomicReferenceError('device info AtomicReference is null')
        snapshot = self._snapshot(reference)
        if snapshot is not None and (not isinstance(snapshot, str)):
            raise _知乎_runtime_device_info_InvalidDeviceSnapshotError('device snapshot is not a String')
        if snapshot is None or str.__len__(snapshot) == 0:
            self._logger('e', 'DeviceCollectorManager', 'cachedEncryptedData is empty')
            return ''
        encoded = self._encode(snapshot)
        if encoded is None:
            raise _知乎_runtime_device_info_NullDeviceBytesError('device snapshot bytes are null')
        if not isinstance(encoded, (bytes, bytearray)):
            raise TypeError('utf8_encoder must return bytes or bytearray')
        length = bytes.__len__(encoded) if isinstance(encoded, bytes) else bytearray.__len__(encoded)
        if length > 2000:
            message = self._format_limit(length, 2000)
            self._logger('j', 'DeviceCollectorManager', message)
            return ''
        return snapshot

    def __repr__(self):
        return 'CachedDeviceInfoProvider()'
_知乎_runtime_device_info_CachedDeviceInfoProvider = CachedDeviceInfoProvider
del CachedDeviceInfoProvider

class DeviceInfoHeaderProvider:
    """Explicit URL/debug/log boundaries around the original cached getter.

    URL matching and debug state are supplied observations, not inferred from
    the host or treated as recovered configuration algorithms. Global invokes
    matches_url first, cached_value unconditionally second, and only then uses
    the original-header/nonempty gates to decide whether to query debug/log.
    """

    def __init__(self, *, cached_provider, url_predicate, debug_enabled_provider, logger):
        if not isinstance(cached_provider, _知乎_runtime_device_info_CachedDeviceInfoProvider):
            raise TypeError('cached_provider must be CachedDeviceInfoProvider')
        for name, callback in (('url_predicate', url_predicate), ('debug_enabled_provider', debug_enabled_provider), ('logger', logger)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._cached = cached_provider
        self._predicate = url_predicate
        self._debug = debug_enabled_provider
        self._logger = logger

    def matches_url(self, url: str) -> bool:
        if not isinstance(url, str):
            raise TypeError('url must be explicit HttpUrl.toString text')
        matched = self._predicate(url)
        if type(matched) is not bool:
            raise TypeError('url_predicate must return bool')
        return matched

    def cached_value(self) -> str:
        return self._cached.get()

    def debug_enabled(self) -> bool:
        enabled = self._debug()
        if type(enabled) is not bool:
            raise TypeError('debug_enabled_provider must return bool')
        return enabled

    def log_header(self, value: str):
        """插件端固定关闭设备请求头日志；任何调试开关都不输出原值。"""
        return None

    def __repr__(self):
        return 'DeviceInfoHeaderProvider()'
_知乎_runtime_device_info_DeviceInfoHeaderProvider = DeviceInfoHeaderProvider
del DeviceInfoHeaderProvider

# ===== 知乎协议：runtime_fingerprint =====

"""Original e.k/p/n header reads over explicit fingerprint singleton state.

This models the ordinary GlobalRequestDecorator path, not server value creation
or FingerprintSession.headers()'s separate TFraud-gated mapping. The caller must
supply observed state; no identifier, token, native SDK value or policy is made up.
"""
from dataclasses import dataclass as _知乎_runtime_fingerprint_dataclass, field as _知乎_runtime_fingerprint_field

class NullFingerprintStateError(RuntimeError):
    """Original Global invokes p/n on a null e.k() singleton (Java NPE)."""
_知乎_runtime_fingerprint_NullFingerprintStateError = NullFingerprintStateError
del NullFingerprintStateError

@_知乎_runtime_fingerprint_dataclass
class FingerprintHeaderState:
    """Explicit mutable e.g (ruid) and e.n (sdk_data) fields, without policy.

    These are raw in-memory strings. Empty/null values remain distinct until the
    original TextUtils.isEmpty header branch. No trimming or validation occurs
    here; OkHttp performs header validation only when a nonempty value is used.
    """
    ruid: str | None = _知乎_runtime_fingerprint_field(default=None, repr=False)
    sdk_data: str | None = _知乎_runtime_fingerprint_field(default=None, repr=False)

    def __post_init__(self):
        for name in ('ruid', 'sdk_data'):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str)):
                raise TypeError(name + ' must be an observed string or None')
_知乎_runtime_fingerprint_FingerprintHeaderState = FingerprintHeaderState
del FingerprintHeaderState

class FingerprintHeaderProvider:
    """Resolve e.k() separately for every p()/n() call, then read its field.

    singleton_provider() returns the explicit current FingerprintHeaderState or
    None. No singleton caching, snapshot across two headers, readiness check,
    TFraud gate or exception handler is added. Returning None reproduces the
    source's null-instance failure before subsequent header work.
    """

    def __init__(self, *, singleton_provider):
        if not callable(singleton_provider):
            raise TypeError('singleton_provider must be callable')
        self._singleton = singleton_provider

    def _state(self) -> _知乎_runtime_fingerprint_FingerprintHeaderState:
        state = self._singleton()
        if state is None:
            raise _知乎_runtime_fingerprint_NullFingerprintStateError('fingerprint singleton is null')
        if not isinstance(state, _知乎_runtime_fingerprint_FingerprintHeaderState):
            raise TypeError('singleton_provider must return FingerprintHeaderState or None')
        return state

    def zst82(self) -> str | None:
        return self._state().ruid

    def zst81(self) -> str | None:
        return self._state().sdk_data

    def __repr__(self):
        return 'FingerprintHeaderProvider()'
_知乎_runtime_fingerprint_FingerprintHeaderProvider = FingerprintHeaderProvider
del FingerprintHeaderProvider

# ===== 知乎协议：runtime_identity =====

"""Original CloudID and authorization algorithms over explicit state adapters.

No identifier or credential is generated or collected. Callbacks represent
Android holder/context/storage and account/config observations. Java Error
adapters must derive from BaseException, outside Python's Exception family.
"""
from dataclasses import dataclass as _知乎_runtime_identity_dataclass, field as _知乎_runtime_identity_field

class NullCloudIDStateError(RuntimeError):
    """Global invokes CloudIDHelper.n on a null r() result (Java NPE)."""
_知乎_runtime_identity_NullCloudIDStateError = NullCloudIDStateError
del NullCloudIDStateError

@_知乎_runtime_identity_dataclass
class CloudIDState:
    """Raw CloudIDHelper.a string; null/empty and whitespace stay distinct."""
    cached_value: str | None = _知乎_runtime_identity_field(default=None, repr=False)

    def __post_init__(self):
        if self.cached_value is not None and (not isinstance(self.cached_value, str)):
            raise TypeError('cached_value must be observed text or None')
_知乎_runtime_identity_CloudIDState = CloudIDState
del CloudIDState

class CloudIDProvider:
    """Global's r -> application context -> n(context) ordinary-request path.

    holder_provider() supplies CloudIDState or None. context_provider() supplies
    an opaque explicit Android context; storage_loader(context) models w.b. A
    null holder still permits the context read before the null-instance failure.
    n checks the field, conditionally assigns the raw loader result, then reads
    the field again. No lock, trimming, fallback, TTL or exception catch is added.
    The holder initializer and storage implementation are separate boundaries.
    """

    def __init__(self, *, holder_provider, context_provider, storage_loader):
        for name, callback in (('holder_provider', holder_provider), ('context_provider', context_provider), ('storage_loader', storage_loader)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._holder = holder_provider
        self._context = context_provider
        self._load = storage_loader

    def get(self) -> str | None:
        state = self._holder()
        context = self._context()
        if state is None:
            raise _知乎_runtime_identity_NullCloudIDStateError('CloudID holder is null')
        if not isinstance(state, _知乎_runtime_identity_CloudIDState):
            raise TypeError('holder_provider must return CloudIDState or None')
        cached = state.cached_value
        if cached is None or cached == '':
            state.cached_value = self._load(context)
        return state.cached_value

    def __repr__(self):
        return 'CloudIDProvider()'
_知乎_runtime_identity_CloudIDProvider = CloudIDProvider
del CloudIDProvider

def _java_nullable_string(value):
    if value is None:
        return 'null'
    if not isinstance(value, str):
        raise TypeError('string observation must be text or None')
    return value
_知乎_runtime_identity__java_nullable_string = _java_nullable_string
del _java_nullable_string

class AuthorizationProvider:
    """Original unpatched Global.getAuthorization with its Exception boundary.

    account_service_provider() returns an opaque service or None;
    current_account_provider(service) returns an opaque account or None;
    access_token_provider(account) returns raw token text or None;
    app_client_provider() reads the explicit public app-client string or None.
    Missing service/account selects oauth. A present account always selects
    Bearer, even with an empty/null token. No token trimming or caching occurs.
    Protected source offsets [0x3a,0xcc) catch Exception, not Java Error. The
    fallback's own config read is outside that protection and may fail outward.
    """

    def __init__(self, *, account_service_provider, current_account_provider, access_token_provider, app_client_provider):
        callbacks = (('account_service_provider', account_service_provider), ('current_account_provider', current_account_provider), ('access_token_provider', access_token_provider), ('app_client_provider', app_client_provider))
        for name, callback in callbacks:
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._service = account_service_provider
        self._account = current_account_provider
        self._token = access_token_provider
        self._client = app_client_provider

    def _oauth(self):
        return 'oauth ' + _知乎_runtime_identity__java_nullable_string(self._client())

    def get(self) -> str:
        try:
            service = self._service()
            if service is None:
                return self._oauth()
            account = self._account(service)
            if account is None:
                return self._oauth()
            return 'Bearer ' + _知乎_runtime_identity__java_nullable_string(self._token(account))
        except Exception:
            return self._oauth()

    def __repr__(self):
        return 'AuthorizationProvider()'
_知乎_runtime_identity_AuthorizationProvider = AuthorizationProvider
del AuthorizationProvider

# ===== 知乎协议：runtime_network =====

"""Explicit saved-11.17 network observations, with no Android discovery.

The service callbacks supply correctly typed service objects or None. They also
own the original application lookup/service-cast boundary: failures there must
escape, rather than being converted to an unavailable network. NetworkInfo
objects expose the original getter results; the provider does not invent them.
"""
import threading as _知乎_runtime_network_threading
_知乎_runtime_network___all__ = ['NetworkTypeProvider']

class NetworkTypeProvider:
    """Recover mj.a.c, m9.i and i9.d/a/b using explicit boundary bindings.

    outer_connectivity_service() and phone_service() include their application
    lookup and service cast. inner_context_provider() supplies the application
    context for m9.i; inner_connectivity_service(context) includes its service
    cast. A callback may return None or propagate its own failure. No callback
    executes in the constructor.

    Managers provide get_active_network_info(). A returned NetworkInfo provides
    is_available(), is_connected(), get_type() and get_subtype(). Getter results
    correspond to the Java return types. The three manager caches are separate;
    their initial values may come from other source callers. None remains
    eligible for acquisition on a later get().
    """

    def __init__(self, outer_connectivity_service, phone_service, inner_context_provider, inner_connectivity_service, *, outer_manager=None, phone_manager=None, inner_manager=None):
        for name, binding in (('outer_connectivity_service', outer_connectivity_service), ('phone_service', phone_service), ('inner_context_provider', inner_context_provider), ('inner_connectivity_service', inner_connectivity_service)):
            if not callable(binding):
                raise TypeError(name + ' must be callable')
        self._outer_connectivity_service = outer_connectivity_service
        self._phone_service = phone_service
        self._inner_context_provider = inner_context_provider
        self._inner_connectivity_service = inner_connectivity_service
        self.outer_manager = outer_manager
        self.phone_manager = phone_manager
        self.inner_manager = inner_manager
        self._inner_lock = _知乎_runtime_network_threading.RLock()

    @staticmethod
    def _active_network_info(manager):
        """Only this Android getter has a swallowing Exception boundary."""
        try:
            return manager.get_active_network_info()
        except Exception:
            return None

    def _get_inner_manager(self, context):
        if self.inner_manager is None:
            with self._inner_lock:
                if self.inner_manager is None:
                    self.inner_manager = self._inner_connectivity_service(context)
        return self.inner_manager

    def _classify(self, context):
        """Original i9.d integer result, preserving repeated getter calls."""
        if context is None:
            return 0
        manager = self._get_inner_manager(context)
        if manager is None:
            return 0
        info = self._active_network_info(manager)
        if info is None or not info.is_available() or (not info.is_connected()):
            return 0
        if info.get_type() == 1:
            return 1
        if info.get_type() == 0:
            subtype = info.get_subtype()
            if subtype == 20:
                return 7
            if subtype in (1, 2, 4, 7, 11):
                return 2
            if subtype in (3, 5, 6, 8, 9, 10, 12, 14, 15):
                return 3
            if subtype == 13:
                return 4
            return 5
        if info.get_type() == 9:
            return 6
        return 0

    def get(self):
        """Return the source's WiFi/2G/3G/4G/5G/unknown string."""
        if self.outer_manager is None:
            self.outer_manager = self._outer_connectivity_service()
        if self.outer_manager is None:
            return 'unknown'
        info = self._active_network_info(self.outer_manager)
        if info is None:
            return 'unknown'
        if info.get_type() == 1:
            return 'WiFi'
        if self.phone_manager is None:
            self.phone_manager = self._phone_service()
        if self.phone_manager is None:
            return 'unknown'
        code = self._classify(self._inner_context_provider())
        return {2: '2G', 3: '3G', 4: '4G', 7: '5G'}.get(code, 'unknown')
_知乎_runtime_network_NetworkTypeProvider = NetworkTypeProvider
del NetworkTypeProvider

# ===== 知乎协议：runtime_user_agent =====

"""Unpatched 11.17 ai and api.util.z User-Agent state machines.

Android/configuration callbacks supply real boundary observations. The z
implementation preserves memory/preferences priority, initialization, dispatch,
wait and notify behavior without inventing a WebView UA or a host main looper.
"""
import threading as _知乎_runtime_user_agent_threading

def _java_string(value: str | None) -> str:
    if value is not None and (not isinstance(value, str)):
        raise TypeError('User-Agent providers must return a string or None')
    return 'null' if value is None else value
_知乎_runtime_user_agent__java_string = _java_string
del _java_string

def sanitize_user_agent(value: str) -> str:
    """ai.d's [^\\x20-\\x7e] removal, without trimming printable spaces."""
    if not isinstance(value, str):
        raise TypeError('User-Agent text must be a string')
    return ''.join((char for char in value if 32 <= ord(char) <= 126))
_知乎_runtime_user_agent_sanitize_user_agent = sanitize_user_agent
del sanitize_user_agent

class WebViewUserAgentProvider:
    """api.util.z.b/c/d/a/h with explicit Android service adapters.

    preferences_provider(name, mode) returns a SharedPreferences adapter with
    get_string(key, default) and edit(); its editor has put_string(key, value)
    returning the editor and apply(). default_user_agent_provider() performs the
    Android WebSettings observation. is_main_thread() and post_to_main(runnable)
    bind the original Looper/Handler boundaries; a post return value is ignored.

    The optional build_string_provider receives release/model/build_id and is
    read only for the manual fallback. None string values append Java "null".
    One instance represents one App's z static state. A supplied condition must
    implement a reentrant monitor's context manager, wait() and notify_all().
    The default Condition uses an RLock. Source has no timeout: a failed post or
    repeatedly failed WebView initialization can leave a worker waiting. This
    class preserves that behavior rather than manufacturing a successful UA.
    """

    def __init__(self, *, preferences_provider, default_user_agent_provider, is_main_thread, post_to_main, build_string_provider=None, cached_value=None, initialized=False, manual_fallback=False, condition=None):
        for name, callback in (('preferences_provider', preferences_provider), ('default_user_agent_provider', default_user_agent_provider), ('is_main_thread', is_main_thread), ('post_to_main', post_to_main)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        if build_string_provider is not None and (not callable(build_string_provider)):
            raise TypeError('build_string_provider must be callable or None')
        if cached_value is not None and (not isinstance(cached_value, str)):
            raise TypeError('cached_value must be a string or None')
        for name, value in (('initialized', initialized), ('manual_fallback', manual_fallback)):
            if type(value) is not bool:
                raise TypeError(name + ' must be bool')
        self._preferences = preferences_provider
        self._default_user_agent = default_user_agent_provider
        self._is_main_thread = is_main_thread
        self._post_to_main = post_to_main
        self._build_string = build_string_provider
        self._condition = condition if condition is not None else _知乎_runtime_user_agent_threading.Condition(_知乎_runtime_user_agent_threading.RLock())
        self.cached_value = cached_value
        self.initialized = initialized
        self.manual_fallback = manual_fallback

    def is_ready(self) -> bool:
        return self.initialized and self.cached_value is not None

    def initialize_webview(self) -> None:
        """z.h: persist before publishing memory; swallow Exception only."""
        if self.is_ready():
            return
        try:
            value = _知乎_runtime_user_agent_sanitize_user_agent(self._default_user_agent())
            preferences = self._preferences('zhihu_webview_settings', 0)
            preferences.edit().put_string('KEY_USER_AGENT', value).apply()
            self.cached_value = value
            self.initialized = True
        except Exception:
            pass

    def initialize_on_main(self) -> None:
        """z.a, called by the posted y runnable; notify after z.h returns."""
        with self._condition:
            self.initialize_webview()
            self._condition.notify_all()

    def post(self, runnable) -> None:
        """z.e: invoke the Handler adapter and discard its boolean result."""
        self._post_to_main(runnable)

    def initialize(self) -> None:
        """z.d: main-thread initialization or post plus a readiness loop."""
        if self.is_ready():
            return
        with self._condition:
            if self._is_main_thread():
                self.initialize_webview()
                return
            self.post(self.initialize_on_main)
            while not self.is_ready():
                try:
                    self._condition.wait()
                except Exception:
                    pass

    def get(self) -> str | None:
        if self.cached_value is not None:
            return self.cached_value
        value = self._preferences('zhihu_webview_settings', 0).get_string('KEY_USER_AGENT', None)
        if value is not None:
            return value
        if self.manual_fallback:
            if self._build_string is None:
                raise ValueError('manual fallback requires explicit Android Build strings')
            return 'Mozilla/5.0 (Linux; Android ' + _知乎_runtime_user_agent__java_string(self._build_string('release')) + '; ' + _知乎_runtime_user_agent__java_string(self._build_string('model')) + ' Build/' + _知乎_runtime_user_agent__java_string(self._build_string('build_id')) + '; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 ' + 'Chrome/57.0.1000.10 Mobile Safari/537.36'
        self.initialize()
        return value

    def __call__(self) -> str | None:
        return self.get()

    def __repr__(self):
        return 'WebViewUserAgentProvider(has_cache=' + str(self.cached_value is not None) + ', initialized=' + str(self.initialized) + ')'
_知乎_runtime_user_agent_WebViewUserAgentProvider = WebViewUserAgentProvider
del WebViewUserAgentProvider

class UserAgentProvider:
    """Lazy ai.b construction; each instance represents one App static state.

    extra_string_provider(key, default) performs a fresh EXTRAS().getString
    observation on each call. None is a Java null string, not a request to use
    the default. Callbacks may raise Exception; the identity block alone catches
    it. BaseException (the adapter for Java Error) propagates everywhere.

    A nonempty cache is returned verbatim, with no callbacks or sanitization.
    The default get() path is the ordinary ai.a(Context) path (hybrid=False).
    Robust hot patches, WebView retrieval and startup ordering are external.
    """

    def __init__(self, *, extra_string_provider, version_name_provider, base_user_agent_provider, explore_enabled_provider=None, explore_version_provider=None, api_cached=None, hybrid_cached=None):
        callbacks = {'extra_string_provider': extra_string_provider, 'version_name_provider': version_name_provider, 'base_user_agent_provider': base_user_agent_provider}
        for name, callback in callbacks.items():
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        for name, callback in (('explore_enabled_provider', explore_enabled_provider), ('explore_version_provider', explore_version_provider)):
            if callback is not None and (not callable(callback)):
                raise TypeError(name + ' must be callable or None')
        for name, value in (('api_cached', api_cached), ('hybrid_cached', hybrid_cached)):
            if value is not None and (not isinstance(value, str)):
                raise TypeError(name + ' must be a string or None')
        self._extra = extra_string_provider
        self._version = version_name_provider
        self._base = base_user_agent_provider
        self._explore = explore_enabled_provider
        self._explore_version = explore_version_provider
        self.api_cached = api_cached
        self.hybrid_cached = hybrid_cached

    def get(self, hybrid: bool=False) -> str:
        if type(hybrid) is not bool:
            raise TypeError('hybrid must be bool')
        cached = self.hybrid_cached if hybrid else self.api_cached
        if cached is not None and cached != '':
            return cached
        parts = ['ZhihuHybrid '] if hybrid else []
        if self._explore is not None and self._explore():
            parts.append('zhihuExplore/')
            if self._explore_version is None:
                raise ValueError('enabled explore requires an explicit explore_version_provider')
            parts.append(_知乎_runtime_user_agent__java_string(self._explore_version()))
            parts.append(' ')
        try:
            parts.append(_知乎_runtime_user_agent__java_string(self._extra('extra_ua_app_id', 'com.zhihu.android')))
            parts.append('/')
            parts.append(_知乎_runtime_user_agent__java_string(self._extra('extra_ua_app_name', 'Futureve')))
            parts.append('/')
            parts.append(_知乎_runtime_user_agent__java_string(self._version()))
        except Exception:
            parts.append(_知乎_runtime_user_agent__java_string(self._extra('extra_ua_app_name', 'Futureve')))
            parts.append('/unknown')
        base = self._base()
        if base is not None and base != '':
            parts.append(' ')
            parts.append(_知乎_runtime_user_agent__java_string(base))
        result = _知乎_runtime_user_agent_sanitize_user_agent(''.join(parts))
        if hybrid:
            self.hybrid_cached = result
        else:
            self.api_cached = result
        return result

    def __repr__(self):
        return 'UserAgentProvider(has_api_cache=' + str(bool(self.api_cached)) + ', has_hybrid_cache=' + str(bool(self.hybrid_cached)) + ')'
_知乎_runtime_user_agent_UserAgentProvider = UserAgentProvider
del UserAgentProvider

# ===== 知乎协议：app_protocol =====

"""App restore-request envelope and signature, with an injected byte encryptor.

Recovered from Zhihu Android 11.13.0 EncryptInterceptor / SignInterceptor. This
module contains only the wire protocol. It does not implement or claim to
replace the native CryptoUtils byte encryption; callers must supply that part.

For share_restore, EncryptInterceptor wraps the JSON in raw Base64 ciphertext
and sets X-Zse-93. SignInterceptor skips signing when that version header and
an encrypted body are present and X-Zse-96 is absent.
Header value normalization is also checked against the exact 11.17 OkHttp DEX.
"""
import base64 as _知乎_app_protocol_base64
import hashlib as _知乎_app_protocol_hashlib
from collections.abc import Callable as _知乎_app_protocol_Callable, Mapping as _知乎_app_protocol_Mapping
from dataclasses import dataclass as _知乎_app_protocol_dataclass
from urllib.parse import urlsplit as _知乎_app_protocol_urlsplit
_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION = '101_1_1.0'
_知乎_app_protocol_SIGNATURE_PREFIX = '1.0_'
_知乎_app_protocol_MAX_SIGNED_BODY_BYTES = 4096
_知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET = object()
_知乎_app_protocol_Encryptor = _知乎_app_protocol_Callable[[bytes], bytes]

@_知乎_app_protocol_dataclass(frozen=True)
class PreparedRequest:
    body: bytes
    headers: dict[str, str]
_知乎_app_protocol_PreparedRequest = PreparedRequest
del PreparedRequest

def _normalized_header_value(value):
    return value.strip(' \t') if isinstance(value, str) else value
_知乎_app_protocol__normalized_header_value = _normalized_header_value
del _normalized_header_value

def normalize_header_values(headers: _知乎_app_protocol_Mapping[str, str]) -> dict[str, str]:
    """Copy values as OkHttp stores valid headers, preserving names and order.

    OkHttp's String.trim() can remove only SP/HTAB from a valid header value;
    its value validator rejects the other ASCII control characters. Validation
    remains the caller's responsibility. Non-ASCII whitespace is preserved.
    """
    return {name: _知乎_app_protocol__normalized_header_value(value) for name, value in headers.items()}
_知乎_app_protocol_normalize_header_values = normalize_header_values
del normalize_header_values

def _header(headers: _知乎_app_protocol_Mapping[str, str], name: str) -> str | None:
    result = None
    for key, value in headers.items():
        if key.lower() == name.lower():
            result = value
    return _知乎_app_protocol__normalized_header_value(result)
_知乎_app_protocol__header = _header
del _header

def _encrypt(encrypt: _知乎_app_protocol_Encryptor, data: bytes) -> bytes:
    result = encrypt(data)
    if not isinstance(result, bytes):
        raise TypeError('encrypt(data) must return bytes')
    return result
_知乎_app_protocol__encrypt = _encrypt
del _encrypt

def build_signature_input(url: str, body: bytes, headers: _知乎_app_protocol_Mapping[str, str], *, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION, declared_body_length=_知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET) -> bytes:
    """Build SignInterceptor's UTF-8 MD5 input from an already encoded body.

    ``url`` must already use the intended HTTP percent encoding, as the App uses
    OkHttp's encodedPath()/encodedQuery(), not a decoded or re-encoded query.
    Header absence and an explicitly empty header are different: only null is
    skipped by the recovered Java code. Cookie, method, host and UA are not
    included in this signature input.

    An omitted declared_body_length uses len(body), preserving the bytes API.
    An explicit value models RequestBody.contentLength(): a signed Java long,
    including -1 for unknown length. None is not a Java primitive long.
    """
    if not isinstance(body, bytes):
        raise TypeError('body must be bytes')
    declared_length = len(body) if declared_body_length is _知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET else declared_body_length
    if type(declared_length) is not int:
        raise TypeError('declared_body_length must be a signed 64-bit int')
    if not -2 ** 63 <= declared_length < 2 ** 63:
        raise ValueError('declared_body_length must be a signed 64-bit int')
    if not isinstance(version, str) or not version:
        raise ValueError('version must be a nonempty string')
    parsed = _知乎_app_protocol_urlsplit(url)
    target = parsed.path or '/'
    if '?' in url.split('#', 1)[0]:
        target += '?' + parsed.query
    parts = [version, target]
    for name in ('x-app-version', 'Authorization', 'x-udid'):
        value = _知乎_app_protocol__header(headers, name)
        if value is not None:
            if not isinstance(value, str):
                raise TypeError(f'{name} must be a string')
            parts.append(value)
    if declared_length != 0 and declared_length <= _知乎_app_protocol_MAX_SIGNED_BODY_BYTES and (0 < len(body) <= _知乎_app_protocol_MAX_SIGNED_BODY_BYTES):
        parts.append(body.decode('utf-8', errors='replace'))
    return '+'.join(parts).encode('utf-8')
_知乎_app_protocol_build_signature_input = build_signature_input
del build_signature_input

def should_sign_request(url: str, body: bytes | None, headers: _知乎_app_protocol_Mapping[str, str], *, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION) -> bool:
    """Reproduce SignInterceptor's default eligibility, including its outer skip.

    A present empty body differs from a null body. Existing signatures with the
    current version are signed again; both headers with another version pass
    through. This decision does not mutate headers or invoke encryption.
    Robust runtime patches and OkHttp URL canonicalization are outside scope.
    """
    if body is not None and (not isinstance(body, bytes)):
        raise TypeError('body must be bytes or None')
    if not isinstance(version, str) or not version:
        raise ValueError('version must be a nonempty string')
    if '/lab/api/config' in (_知乎_app_protocol_urlsplit(url).path or '/'):
        return False
    x93 = _知乎_app_protocol__header(headers, 'x-zse-93')
    x96 = _知乎_app_protocol__header(headers, 'x-zse-96')
    if x93 and (not x96) and (body is not None):
        return False
    if x93 and x96:
        return x93 == version
    return True
_知乎_app_protocol_should_sign_request = should_sign_request
del should_sign_request

def prepare_request(url: str, body: bytes, headers: _知乎_app_protocol_Mapping[str, str], *, encrypt: _知乎_app_protocol_Encryptor, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION) -> _知乎_app_protocol_PreparedRequest:
    """Encrypt and explicitly sign a body for callers that use both steps."""
    prepared = _知乎_app_protocol_encrypt_wire_request(body, headers, encrypt=encrypt, version=version)
    return _知乎_app_protocol_sign_wire_request(url, prepared.body, prepared.headers, encrypt=encrypt, version=version)
_知乎_app_protocol_prepare_request = prepare_request
del prepare_request

def encrypt_wire_request(body: bytes, headers: _知乎_app_protocol_Mapping[str, str], *, encrypt: _知乎_app_protocol_Encryptor, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION) -> _知乎_app_protocol_PreparedRequest:
    """Wrap an encrypted POST body and attach its version header for share_restore."""
    if not isinstance(body, bytes):
        raise TypeError('body must be bytes')
    if not isinstance(version, str) or not version:
        raise ValueError('version must be a nonempty string')
    wire_body = _知乎_app_protocol_base64.b64encode(_知乎_app_protocol__encrypt(encrypt, body))
    copied = {key: value for key, value in headers.items() if key.lower() not in ('x-zse-93', 'x-zse-96')}
    copied['X-Zse-93'] = version
    return _知乎_app_protocol_PreparedRequest(body=wire_body, headers=_知乎_app_protocol_normalize_header_values(copied))
_知乎_app_protocol_encrypt_wire_request = encrypt_wire_request
del encrypt_wire_request

def sign_wire_request(url: str, body: bytes, headers: _知乎_app_protocol_Mapping[str, str], *, encrypt: _知乎_app_protocol_Encryptor, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION, declared_body_length=_知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET) -> _知乎_app_protocol_PreparedRequest:
    """Sign an already prepared body, including GET/SDK paths not encrypted here."""
    if not isinstance(body, bytes):
        raise TypeError('body must be bytes')
    copied = {key: value for key, value in headers.items() if key.lower() not in ('x-zse-93', 'x-zse-96')}
    digest = _知乎_app_protocol_hashlib.md5(_知乎_app_protocol_build_signature_input(url, body, copied, version=version, declared_body_length=declared_body_length)).hexdigest().encode('ascii')
    signature = _知乎_app_protocol_SIGNATURE_PREFIX + _知乎_app_protocol_base64.b64encode(_知乎_app_protocol__encrypt(encrypt, digest)).decode('ascii')
    copied['X-Zse-93'] = version
    copied['X-Zse-96'] = signature
    return _知乎_app_protocol_PreparedRequest(body=body, headers=_知乎_app_protocol_normalize_header_values(copied))
_知乎_app_protocol_sign_wire_request = sign_wire_request
del sign_wire_request

def _ordered_header_items(headers):
    ordered = getattr(headers, 'wire_header_items', None)
    if ordered is None:
        return None
    ordered = tuple(ordered)
    last_values = {name.lower(): value for name, value in ordered}
    ApiHeaderMap = _知乎_api_headers_ApiHeaderMap
    if isinstance(headers, ApiHeaderMap):
        occurrences, legacy_occurrences = ({}, {})
        for name, value in ordered:
            occurrences.setdefault(name.lower(), []).append(value)
        for name, value in tuple(headers.items()) + headers.extra_header_fields:
            legacy_occurrences.setdefault(name.lower(), []).append(value)
        consistent = occurrences == legacy_occurrences
    else:
        consistent = last_values == {name.lower(): value for name, value in headers.items()}
    if not consistent:
        raise ValueError('ordered header fields differ from their mapping')
    return ordered
_知乎_app_protocol__ordered_header_items = _ordered_header_items
del _ordered_header_items

class SignedHeaderMap(dict):
    """Last-value mapping plus all ordered application-header occurrences.

    Consumers that need the HTTP fields use wire_header_items. A plain dict
    conversion intentionally exposes only the last case-insensitive value.
    """

    def __init__(self, fields):
        super().__init__()
        fields = tuple(fields)
        seen, extras = (set(), [])
        for name, value in fields:
            lowered = name.lower()
            if lowered in seen:
                extras.append((name, value))
            seen.add(lowered)
            for existing in tuple(self):
                if existing.lower() == lowered:
                    del self[existing]
            self[name] = value
        self.wire_header_items = fields
        self.extra_header_fields = tuple(extras)
_知乎_app_protocol_SignedHeaderMap = SignedHeaderMap
del SignedHeaderMap

@_知乎_app_protocol_dataclass(frozen=True)
class InterceptedRequest:
    """An offline interceptor result retaining every ordered header occurrence.

    header_items is a sequence, because an ordinary dict loses repeated fields.
    This carrier is independent of the production HTTP transport.
    """
    body: bytes | None
    header_items: tuple[tuple[str, str], ...]
    signed: bool

    @property
    def headers(self):
        return _知乎_app_protocol_SignedHeaderMap(self.header_items)
_知乎_app_protocol_InterceptedRequest = InterceptedRequest
del InterceptedRequest

class _HeaderOccurrences:

    def __init__(self, fields):
        self.fields = fields

    def items(self):
        return self.fields
_知乎_app_protocol__HeaderOccurrences = _HeaderOccurrences
del _HeaderOccurrences

def intercept_wire_request(url: str, body: bytes | None, headers, *, encrypt: _知乎_app_protocol_Encryptor, version: str=_知乎_app_protocol_DEFAULT_ENCRYPT_VERSION, declared_body_length=_知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET) -> _知乎_app_protocol_InterceptedRequest:
    """Apply SignInterceptor's default decision and append, preserving duplicates.

    headers accepts a mapping or ordered (name, value) pairs. Pass every wire
    occurrence explicitly as pairs when the source contains repeated fields.
    Inputs must already be valid OkHttp headers and an encoded HTTP URL. Only
    SP/HTAB storage trimming is performed here; URL/header validation, streaming
    RequestBody behavior and Robust patches belong to the caller/runtime.

    As in k(), X-Zse-96 precedes the newly appended X-Zse-93. Existing headers
    remain in order, and signature inputs use their last case-insensitive values.
    A skipped request never calls encrypt. None and b"" remain distinct bodies.
    Existing explicit sign_wire_request/prepare_request APIs retain their meaning.
    declared_body_length is read only for a present body on the signing path;
    skipped requests and a Java null body do not query or validate that value.
    """
    if isinstance(headers, _知乎_app_protocol_Mapping):
        fields = _知乎_app_protocol__ordered_header_items(headers)
        if fields is None:
            fields = tuple(headers.items()) + tuple(getattr(headers, 'extra_header_fields', ()))
    else:
        fields = headers
    normalized = []
    for name, value in fields:
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError('header names and values must be strings')
        normalized.append((name, _知乎_app_protocol__normalized_header_value(value)))
    items = tuple(normalized)
    occurrences = _知乎_app_protocol__HeaderOccurrences(items)
    if not _知乎_app_protocol_should_sign_request(url, body, occurrences, version=version):
        return _知乎_app_protocol_InterceptedRequest(body, items, False)
    digest = _知乎_app_protocol_hashlib.md5(_知乎_app_protocol_build_signature_input(url, b'' if body is None else body, occurrences, version=version, declared_body_length=_知乎_app_protocol__DECLARED_BODY_LENGTH_UNSET if body is None else declared_body_length)).hexdigest().encode('ascii')
    signature = _知乎_app_protocol_SIGNATURE_PREFIX + _知乎_app_protocol_base64.b64encode(_知乎_app_protocol__encrypt(encrypt, digest)).decode('ascii')
    return _知乎_app_protocol_InterceptedRequest(body, items + (('X-Zse-96', signature), ('X-Zse-93', _知乎_app_protocol__normalized_header_value(version))), True)
_知乎_app_protocol_intercept_wire_request = intercept_wire_request
del intercept_wire_request


def encrypt_intercepted_request(
    url: str, body: bytes | None, headers, *,
    encrypt: _知乎_app_protocol_Encryptor,
    version: str = _知乎_app_protocol_DEFAULT_ENCRYPT_VERSION,
) -> _知乎_app_protocol_InterceptedRequest:
    """Encrypt once, then use the recovered default SignInterceptor decision."""
    if body is None:
        return _知乎_app_protocol_intercept_wire_request(
            url, body, headers, encrypt=encrypt, version=version)
    if not isinstance(body, bytes):
        raise TypeError('body must be bytes or None')
    if not isinstance(version, str) or not version:
        raise ValueError('version must be a nonempty string')
    if isinstance(headers, _知乎_app_protocol_Mapping):
        fields = _知乎_app_protocol__ordered_header_items(headers)
        if fields is None:
            fields = tuple(headers.items()) + tuple(getattr(headers, 'extra_header_fields', ()))
    else:
        fields = headers
    normalized = []
    for name, value in fields:
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError('header names and values must be strings')
        normalized.append((name, _知乎_app_protocol__normalized_header_value(value)))
    wire_body = _知乎_app_protocol_base64.b64encode(
        _知乎_app_protocol__encrypt(encrypt, body))
    normalized.append(('X-Zse-93', _知乎_app_protocol__normalized_header_value(version)))
    return _知乎_app_protocol_intercept_wire_request(
        url, wire_body, normalized, encrypt=encrypt, version=version)
_知乎_app_protocol_encrypt_intercepted_request = encrypt_intercepted_request
del encrypt_intercepted_request

# ===== 知乎协议：api_headers =====

"""Reader API decorators recovered from the saved Android 11.17 default path.

The context belongs to this client. Empty canvas cache and absent advertising
settings use the APK defaults; they do not describe another App's saved state.
Device IDs, DNS observations, page history and SDK tokens are not fabricated.
"""
from dataclasses import dataclass as _知乎_api_headers_dataclass, field as _知乎_api_headers_field
from collections.abc import Mapping as _知乎_api_headers_Mapping
from collections import deque as _知乎_api_headers_deque
import base64 as _知乎_api_headers_base64
import re as _知乎_api_headers_re
from types import MappingProxyType as _知乎_api_headers_MappingProxyType
import unicodedata as _知乎_api_headers_unicodedata
import threading as _知乎_api_headers_threading
from urllib.parse import urlsplit as _知乎_api_headers_urlsplit
import uuid as _知乎_api_headers_uuid
_知乎_api_headers_UserAgentProvider = _知乎_runtime_user_agent_UserAgentProvider
_知乎_api_headers_NetworkTypeProvider = _知乎_runtime_network_NetworkTypeProvider
_知乎_api_headers_AppMetadataProvider = _知乎_runtime_app_metadata_AppMetadataProvider
_知乎_api_headers_FingerprintHeaderProvider = _知乎_runtime_fingerprint_FingerprintHeaderProvider
_知乎_api_headers_CloudIDProvider = _知乎_runtime_identity_CloudIDProvider
_知乎_api_headers_AuthorizationProvider = _知乎_runtime_identity_AuthorizationProvider
_知乎_api_headers_DeviceInfoHeaderProvider = _知乎_runtime_device_info_DeviceInfoHeaderProvider

def _java_int(value: str) -> int:
    negative = value.startswith('-')
    digits = value[1:] if value.startswith(('-', '+')) else value
    if not digits:
        raise ValueError('invalid canvas version component')
    result = 0
    limit = 2147483648 if negative else 2147483647
    for char in digits:
        if ord(char) > 65535:
            raise ValueError('invalid canvas version component')
        try:
            digit = _知乎_api_headers_unicodedata.decimal(char)
        except ValueError:
            raise ValueError('invalid canvas version component') from None
        result = result * 10 + digit
        if result > limit:
            raise ValueError('canvas version component overflows Java int')
    return -result if negative else result
_知乎_api_headers__java_int = _java_int
del _java_int

def _version_parts(value: str) -> list[str]:
    parts = value.split('.')
    while parts and parts[-1] == '':
        parts.pop()
    return parts
_知乎_api_headers__version_parts = _version_parts
del _version_parts

def _compare_versions(left: str, right: str) -> int:
    for a, b in zip(_知乎_api_headers__version_parts(left), _知乎_api_headers__version_parts(right)):
        first, second = (_知乎_api_headers__java_int(a), _知乎_api_headers__java_int(b))
        if first != second:
            return (first > second) - (first < second)
    return 0
_知乎_api_headers__compare_versions = _compare_versions
del _compare_versions

def format_ad_header(canvas_version: str | None=None, ad_preference: bool=False) -> str:
    if canvas_version is not None and (not isinstance(canvas_version, str)):
        raise TypeError('canvas_version must be a string or None')
    if type(ad_preference) is not bool:
        raise TypeError('ad_preference must be bool')
    if not canvas_version:
        version = '1.0'
    else:
        version = '5.1' if _知乎_api_headers__compare_versions('5.1', canvas_version) > 0 else canvas_version
    return f'canvas_version:v={version};setting:cad={int(ad_preference)}'
_知乎_api_headers_format_ad_header = format_ad_header
del format_ad_header

def _valid_value(value):
    if not isinstance(value, str) or any((ord(c) < 32 and c != '\t' or ord(c) > 126 for c in value)):
        raise ValueError('invalid API header value')
_知乎_api_headers__valid_value = _valid_value
del _valid_value

def _java_long(value: str) -> int:
    negative = value.startswith('-')
    digits = value[1:] if value.startswith(('-', '+')) else value
    if not digits:
        raise ValueError('invalid Java long')
    result = 0
    limit = 1 << 63 if negative else (1 << 63) - 1
    for char in digits:
        if ord(char) > 65535:
            raise ValueError('invalid Java long')
        try:
            digit = _知乎_api_headers_unicodedata.decimal(char)
        except ValueError:
            raise ValueError('invalid Java long') from None
        result = result * 10 + digit
        if result > limit:
            raise ValueError('Java long overflow')
    return -result if negative else result
_知乎_api_headers__java_long = _java_long
del _java_long

def client_ip_to_long(client_ip: str | None) -> int:
    """Execute the recovered f7.a rules, including nonstandard IPv4 inputs.

    The APK parses four Java longs and shifts/adds with signed 64-bit wrapping.
    It does not validate each component as an octet. A strict IPv4 parser would
    change its behavior. This is for observed DNS client_ip, never source_ip.
    """
    if client_ip is not None and (not isinstance(client_ip, str)):
        raise TypeError('DNS client_ip must be a string or None')
    if not client_ip:
        return 0
    parts = _知乎_api_headers__version_parts(client_ip)
    if len(parts) != 4:
        return 0
    try:
        a, b, c, d = (_知乎_api_headers__java_long(part) for part in parts)
    except ValueError:
        return 0
    result = (a << 24) + (b << 16) + (c << 8) + d
    return (result + (1 << 63)) % (1 << 64) - (1 << 63)
_知乎_api_headers_client_ip_to_long = client_ip_to_long
del client_ip_to_long

class DnsClientIpCache:
    """In-memory equivalent of DNS e.q/c/d/e/f, with explicit observations.

    Empty events leave the cache alone. Every nonempty event updates the raw
    last value and converted long, even when conversion returns zero. IPv4 and
    IPv6 observations share that last long; there is no invented TTL/fallback.
    """

    def __init__(self):
        self._lock = _知乎_api_headers_threading.RLock()
        self._last = self._ipv4 = self._ipv6 = None
        self._long = 0
        self._observations = 0

    @property
    def last_client_ip_long(self) -> int:
        with self._lock:
            return self._long

    def _metadata(self):
        return {'has_client_ip': bool(self._last), 'has_ipv4_observation': bool(self._ipv4), 'has_ipv6_observation': bool(self._ipv6), 'x_client_ri_available': self._long > 0, 'observation_count': self._observations}

    def metadata(self) -> dict:
        """Return flags/counts only, without the observed IP or its numeric form."""
        with self._lock:
            return self._metadata()

    def record(self, client_ip: str | None, *, is_ipv6: bool=False) -> dict:
        if client_ip is not None and (not isinstance(client_ip, str)):
            raise TypeError('DNS client_ip must be a string or None')
        if type(is_ipv6) is not bool:
            raise TypeError('is_ipv6 must be bool')
        with self._lock:
            if client_ip:
                converted = _知乎_api_headers_client_ip_to_long(client_ip)
                self._last, self._long = (client_ip, converted)
                if is_ipv6:
                    self._ipv6 = client_ip
                else:
                    self._ipv4 = client_ip
                self._observations += 1
            return {'updated': bool(client_ip), **self._metadata()}
_知乎_api_headers_DnsClientIpCache = DnsClientIpCache
del DnsClientIpCache
_知乎_api_headers__DEFAULT_DNS_CLIENT_IP_CACHE = _知乎_api_headers_DnsClientIpCache()
_知乎_api_headers_SUGER_FIELD_ORDER = ('UDID', 'ANDROID_ID', 'VERCODEOFHMS', 'VERCODEOFAG', 'OAID_MSA', 'OAID', 'OAID_H', 'COORD_LAT', 'COORD_LNG', 'COORD_TIMESTAMP', 'LBS', 'LBS_LENGTH', 'LBS_TS', 'X-AD-IPV4', 'ALISUTS', 'ALISBTS')
_知乎_api_headers__SUGER_INPUTS = frozenset(_知乎_api_headers_SUGER_FIELD_ORDER) - {'LBS_LENGTH'}
_知乎_api_headers__DOUBLE_TEXT = _知乎_api_headers_re.compile('(?:-?(?:[0-9]+\\.[0-9]+(?:E-?[0-9]+)?|Infinity)|NaN)\\Z')

def _java_string(value: str) -> str:
    return value.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
_知乎_api_headers__java_string = _java_string
del _java_string

def _suger_object_text(value):
    if value is None:
        return None
    if isinstance(value, str):
        return _知乎_api_headers__java_string(value)
    if type(value) is bool:
        return 'true' if value else 'false'
    if type(value) is int and -(1 << 63) <= value < 1 << 63:
        return str(value)
    raise TypeError('SUGER values require explicit Java text, bool or signed long')
_知乎_api_headers__suger_object_text = _suger_object_text
del _suger_object_text

def _suger_present(value):
    text = _知乎_api_headers__suger_object_text(value)
    return text is not None and text != '' and (text.lower() != 'null')
_知乎_api_headers__suger_present = _suger_present
del _suger_present

def _suger_long(value, name):
    if type(value) is not int or not -(1 << 63) <= value < 1 << 63:
        raise TypeError(name + ' must be an explicit signed long timestamp')
_知乎_api_headers__suger_long = _suger_long
del _suger_long

@_知乎_api_headers_dataclass(frozen=True)
class SugerState:
    """Explicit outputs of this client's enabled device/advertising providers.

    OAID values must already satisfy their provider feature gates. Coordinates
    are cached Java Double.toString text, with their original seconds timestamp;
    LBS_TS is the original milliseconds timestamp. No float conversion, current
    timestamp, device discovery or JNI token collection is inferred here.
    """
    values: _知乎_api_headers_Mapping = _知乎_api_headers_field(default_factory=dict, repr=False)
    app_mode: int = 0
    privacy_enabled: bool | None = None
    privacy_config_error: bool = False
    ad_ipv4_cache: str | None = _知乎_api_headers_field(default='0.0.0.0', repr=False)

    def __post_init__(self):
        if not isinstance(self.values, _知乎_api_headers_Mapping):
            raise TypeError('SUGER values must be an explicit mapping')
        copied = dict(self.values)
        if any((name not in _知乎_api_headers__SUGER_INPUTS for name in copied)):
            raise ValueError('unknown or derived SUGER input field')
        for value in copied.values():
            _知乎_api_headers__suger_object_text(value)
        if type(self.app_mode) is not int or not -(1 << 31) <= self.app_mode < 1 << 31:
            raise TypeError('app_mode must be a Java int')
        if self.privacy_enabled is not None and type(self.privacy_enabled) is not bool:
            raise TypeError('privacy_enabled must be bool or None')
        if type(self.privacy_config_error) is not bool:
            raise TypeError('privacy_config_error must be bool')
        if self.ad_ipv4_cache is not None and (not isinstance(self.ad_ipv4_cache, str)):
            raise TypeError('ad_ipv4_cache must be explicit text or None')
        coords = ('COORD_LAT', 'COORD_LNG', 'COORD_TIMESTAMP')
        if any((name in copied and copied[name] is not None for name in coords)):
            for name in coords[:2]:
                value = copied.get(name)
                if not isinstance(value, str) or not _知乎_api_headers__DOUBLE_TEXT.fullmatch(value):
                    raise ValueError('coordinates require both cached Java Double.toString values')
            _知乎_api_headers__suger_long(copied.get('COORD_TIMESTAMP'), 'COORD_TIMESTAMP')
        lbs = copied.get('LBS')
        if lbs is not None and (not isinstance(lbs, str)):
            raise TypeError('LBS must be explicit text or None')
        if lbs:
            _知乎_api_headers__suger_long(copied.get('LBS_TS'), 'LBS_TS')
        for name in ('X-AD-IPV4', 'ALISUTS', 'ALISBTS'):
            if copied.get(name) is not None and (not isinstance(copied[name], str)):
                raise TypeError(name + ' must be explicit text or None')
        object.__setattr__(self, 'values', _知乎_api_headers_MappingProxyType(copied))
_知乎_api_headers_SugerState = SugerState
del SugerState

def _suger_privacy_blocked(state):
    return state.app_mode == 1 and (state.privacy_config_error or state.privacy_enabled is True)
_知乎_api_headers__suger_privacy_blocked = _suger_privacy_blocked
del _suger_privacy_blocked

def _suger_raw(state):
    values = state.values
    selected = {name: values.get(name) for name in _知乎_api_headers_SUGER_FIELD_ORDER[:7]}
    lat, lng = (values.get('COORD_LAT'), values.get('COORD_LNG'))
    if lat is not None and lng is not None and (float(lat) != 0.0 or float(lng) != 0.0):
        for name in ('COORD_LAT', 'COORD_LNG', 'COORD_TIMESTAMP'):
            selected[name] = values[name]
    lbs = values.get('LBS')
    if lbs:
        selected['LBS'] = lbs
        selected['LBS_LENGTH'] = len(lbs.encode('utf-16-le', 'surrogatepass')) // 2
        selected['LBS_TS'] = values['LBS_TS']
    ipv4 = values.get('X-AD-IPV4', '0.0.0.0')
    if ipv4 == '0.0.0.0':
        ipv4 = state.ad_ipv4_cache
    if ipv4 != '0.0.0.0':
        selected['X-AD-IPV4'] = ipv4
    for name in ('ALISUTS', 'ALISBTS'):
        value = values.get(name)
        if value is not None and value != '' and (value != '-1'):
            selected[name] = value
    return ';'.join((name + '=' + _知乎_api_headers__suger_object_text(selected[name]) for name in _知乎_api_headers_SUGER_FIELD_ORDER if name in selected and _知乎_api_headers__suger_present(selected[name])))
_知乎_api_headers__suger_raw = _suger_raw
del _suger_raw

class SugerProvider:
    """Memory-only explicit state and the APK's raw-string/Base64 cache."""

    def __init__(self, state: _知乎_api_headers_SugerState | None=None):
        self._lock = _知乎_api_headers_threading.RLock()
        self._state = None
        self._cloud_id = None
        self._raw = self._encoded = None
        self._encode_count = self._cache_hits = 0
        self.set_state(state)

    def __repr__(self):
        return 'SugerProvider(explicit_state=' + str(self._state is not None) + ')'

    def set_state(self, state: _知乎_api_headers_SugerState | None):
        if state is not None and (not isinstance(state, _知乎_api_headers_SugerState)):
            raise TypeError('SUGER state must be SugerState or None')
        with self._lock:
            self._state = state

    def remember_cloud_id(self, cloud_id: str | None):
        if cloud_id is not None and (not isinstance(cloud_id, str)):
            raise TypeError('CloudID must be actual provider text or None')
        with self._lock:
            if not self._cloud_id and cloud_id:
                self._cloud_id = _知乎_api_headers__java_string(cloud_id)

    def value(self, *, cloud_id: str | None=None) -> str | None:
        with self._lock:
            state = self._state
            if state is None or _知乎_api_headers__suger_privacy_blocked(state):
                return None
            self.remember_cloud_id(cloud_id)
            if 'UDID' not in state.values and self._cloud_id:
                values = {'UDID': self._cloud_id, **state.values}
                state = _知乎_api_headers_SugerState(values, state.app_mode, state.privacy_enabled, state.privacy_config_error, state.ad_ipv4_cache)
            raw = _知乎_api_headers__suger_raw(state)
            if raw == self._raw:
                self._cache_hits += 1
                return self._encoded
            self._raw = raw
            self._encoded = _知乎_api_headers_base64.b64encode(raw.encode('utf-8', 'replace')).decode('ascii')
            self._encode_count += 1
            return self._encoded

    def metadata(self):
        with self._lock:
            return {'has_explicit_state': self._state is not None, 'privacy_blocked': self._state is not None and _知乎_api_headers__suger_privacy_blocked(self._state), 'has_cloud_id': bool(self._cloud_id), 'has_encoded_value': bool(self._encoded), 'encode_count': self._encode_count, 'cache_hits': self._cache_hits}
_知乎_api_headers_SugerProvider = SugerProvider
del SugerProvider

class NullPageIdError(RuntimeError):
    """A nonempty lookup reached a stored null ID, like String.equals on null."""
_知乎_api_headers_NullPageIdError = NullPageIdError
del NullPageIdError

class PageContext:
    """Mutable page-ID reference corresponding to Za page.a's b/c/o field."""

    def __init__(self, page_id: str | None=None):
        self._lock = _知乎_api_headers_threading.RLock()
        self.page_id = page_id

    @property
    def page_id(self) -> str | None:
        with self._lock:
            return self._page_id

    @page_id.setter
    def page_id(self, value: str | None):
        if value is not None and (not isinstance(value, str)):
            raise TypeError('page_id must be actual page-event text or None')
        with self._lock:
            self._page_id = _知乎_api_headers__java_string(value) if value is not None else None

    def set_page_id(self, value: str | None):
        self.page_id = value

    def __repr__(self):
        return 'PageContext(has_page_id=' + str(bool(self.page_id)) + ')'
_知乎_api_headers_PageContext = PageContext
del PageContext

class RecentPageQueue:
    """Za's ten-entry page-link queue, retaining object references and repeats.

    This models addZaPage/getRecentPage only. The separate twenty-entry page
    cache, weak-page APIs and complete analytics lifecycle are not inferred.
    """
    CAPACITY = 10

    def __init__(self):
        self._lock = _知乎_api_headers_threading.RLock()
        self._pages = _知乎_api_headers_deque()
        self._recorded = 0

    def _metadata(self):
        recent = self._pages[-1] if self._pages else None
        return {'capacity': self.CAPACITY, 'page_count': len(self._pages), 'recorded_events': self._recorded, 'has_recent_page': recent is not None, 'has_recent_page_id': recent is not None and bool(recent.page_id)}

    def metadata(self) -> dict:
        """Flags and counts only; no page IDs or object identifiers."""
        with self._lock:
            return self._metadata()

    def add_page(self, page: _知乎_api_headers_PageContext | None) -> dict:
        if page is not None and (not isinstance(page, _知乎_api_headers_PageContext)):
            raise TypeError('page must be PageContext or None')
        with self._lock:
            updated = page is not None and bool(page.page_id)
            if updated:
                if len(self._pages) >= self.CAPACITY:
                    self._pages.popleft()
                self._pages.append(page)
                self._recorded += 1
            return {'updated': updated, **self._metadata()}

    def get_recent_page(self, query: str | None=None) -> _知乎_api_headers_PageContext | None:
        if query is not None and (not isinstance(query, str)):
            raise TypeError('page lookup must be text or None')
        query = _知乎_api_headers__java_string(query) if query is not None else None
        with self._lock:
            if not self._pages:
                return None
            if not query:
                return self._pages[-1]
            for page in reversed(self._pages):
                stored = page.page_id
                if stored is None:
                    raise _知乎_api_headers_NullPageIdError('stored page_id is null during nonempty lookup')
                if stored == query:
                    return page
            return None
_知乎_api_headers_RecentPageQueue = RecentPageQueue
del RecentPageQueue
_知乎_api_headers__DEFAULT_RECENT_PAGES = _知乎_api_headers_RecentPageQueue()

class MsIdSdkUnavailableError(RuntimeError):
    """An explicit SDK operation needs a real binding not present in Python."""
_知乎_api_headers_MsIdSdkUnavailableError = MsIdSdkUnavailableError
del MsIdSdkUnavailableError

@_知乎_api_headers_dataclass(frozen=True)
class MsIdPolicy:
    """Explicit predicates read by gf.h/a, without inferred consent/login state."""
    runtime_flag: bool = False
    app_mode_is_3: bool = False
    optimise: bool = False

    def __post_init__(self):
        if any((type(value) is not bool for value in (self.runtime_flag, self.app_mode_is_3, self.optimise))):
            raise TypeError('MSID policy predicates must be bool')

    @property
    def blocked(self):
        return not (self.runtime_flag and self.app_mode_is_3)
_知乎_api_headers_MsIdPolicy = MsIdPolicy
del MsIdPolicy

class MsIdProvider:
    """gf's memory cache, explicit SDK lifecycle, and CloudID bridge cache.

    There is no implicit preference-file read, native SDK call or ID generator.
    cached_value must be actual cached/SDK data. Bindings supplied to explicit
    get_query_id operations must perform the real SDK calls in their context.
    Ordinary request headers only read cached_value; they never query the SDK.
    """

    def __init__(self, cached_value: str | None=None, cloud_id_value: str | None=None):
        self._lock = _知乎_api_headers_threading.RLock()
        self._init_lock = _知乎_api_headers_threading.RLock()
        self._cached = self._text(cached_value)
        self._cloud_id_msid = self._text(cloud_id_value)
        self._initialised = False
        self._init_attempts = self._query_attempts = self._sdk_failures = 0
        self._init_results = self._query_results = 0

    @staticmethod
    def _text(value):
        if value is not None and (not isinstance(value, str)):
            raise TypeError('MSID must be actual SDK/cache text or None')
        return _知乎_api_headers__java_string(value) if value is not None else None

    @staticmethod
    def _policy(policy):
        if not isinstance(policy, _知乎_api_headers_MsIdPolicy):
            raise TypeError('MSID policy must be MsIdPolicy')
        return policy

    @staticmethod
    def _binding(value, name):
        if not callable(value):
            raise _知乎_api_headers_MsIdSdkUnavailableError('real MSID SDK binding unavailable: ' + name)

    @property
    def cached_value(self) -> str | None:
        with self._lock:
            return self._cached

    def _bridge(self, notify_cloud_id=None):
        with self._lock:
            value = self._cached
            changed = bool(value) and (not self._cloud_id_msid)
            if changed:
                self._cloud_id_msid = value
        if changed and notify_cloud_id is not None:
            notify_cloud_id(value)

    def initialise(self, policy: _知乎_api_headers_MsIdPolicy, *, initialise_sdk=None, configure_sdk=None, after_init=None) -> bool:
        policy = self._policy(policy)
        if policy.blocked:
            return False
        with self._init_lock:
            with self._lock:
                if self._initialised:
                    return True
            self._binding(initialise_sdk, 'initialise_sdk')
            self._binding(configure_sdk, 'configure_sdk')
            with self._lock:
                self._init_attempts += 1
            try:
                initialise_sdk(True)
                for name in ('pkglist', 'cdlmt', 'wifi'):
                    configure_sdk(name, '1')
                with self._lock:
                    self._initialised = True
                if after_init is not None:
                    after_init()
                return True
            except Exception:
                with self._lock:
                    self._sdk_failures += 1
                return False

    def get_query_id(self, policy: _知乎_api_headers_MsIdPolicy, *, initialise_sdk=None, configure_sdk=None, query_sdk=None, notify_cloud_id=None, after_init=None) -> str | None:
        policy = self._policy(policy)
        if policy.blocked:
            return ''
        value = self.cached_value
        if policy.optimise:
            return value if value else ''
        if not value:
            if not self.initialise(policy, initialise_sdk=initialise_sdk, configure_sdk=configure_sdk, after_init=after_init):
                return ''
            self._binding(query_sdk, 'query_sdk')
            with self._lock:
                self._query_attempts += 1
            try:
                result = self._text(query_sdk(True))
                with self._lock:
                    self._cached = result
            except Exception:
                with self._lock:
                    self._sdk_failures += 1
        self._bridge(notify_cloud_id)
        return self.cached_value

    def sdk_init_result(self, value: str | None, *, notify_cloud_id=None, report=None) -> dict:
        value = self._text(value)
        with self._lock:
            self._cached = value
            self._init_results += 1
        self._bridge(notify_cloud_id)
        if report is not None:
            report(value)
        return self.metadata()

    def sdk_query_result(self, value: str | None, *, notify_cloud_id=None, report=None, persist=None, callback=None) -> dict:
        value = self._text(value)
        with self._lock:
            self._cached = value
            self._query_results += 1
        self._bridge(notify_cloud_id)
        if report is not None:
            report(value)
        if persist is not None:
            persist(value)
        if callback is not None:
            callback(value)
        return self.metadata()

    def metadata(self) -> dict:
        with self._lock:
            return {'has_cached_value': bool(self._cached), 'initialised': self._initialised, 'has_cloud_id_bridge_value': bool(self._cloud_id_msid), 'initialisation_attempts': self._init_attempts, 'query_attempts': self._query_attempts, 'sdk_failures': self._sdk_failures, 'init_results': self._init_results, 'query_results': self._query_results}

    def __repr__(self):
        return 'MsIdProvider(has_cached_value=' + str(bool(self.cached_value)) + ')'
_知乎_api_headers_MsIdProvider = MsIdProvider
del MsIdProvider
_知乎_api_headers__DEFAULT_MSID_PROVIDER = _知乎_api_headers_MsIdProvider()

@_知乎_api_headers_dataclass(frozen=True)
class RequestSignalState:
    """Explicit cached SPI outputs; no WiFi, location or ID is collected here.

    None models an unavailable provider/cache field. Location values are the
    provider's original strings, not coordinates converted or rounded here.
    """
    ssidkey: str | None = _知乎_api_headers_field(default=None, repr=False)
    bssidkey: str | None = _知乎_api_headers_field(default=None, repr=False)
    longitude: str | None = _知乎_api_headers_field(default=None, repr=False)
    latitude: str | None = _知乎_api_headers_field(default=None, repr=False)
    oaid: str | None = _知乎_api_headers_field(default=None, repr=False)

    def __post_init__(self):
        for name in ('ssidkey', 'bssidkey', 'longitude', 'latitude', 'oaid'):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str)):
                raise TypeError(name + ' must be explicit provider text or None')
_知乎_api_headers_RequestSignalState = RequestSignalState
del RequestSignalState

@_知乎_api_headers_dataclass(frozen=True)
class GlobalRuntimeHeaders:
    """Explicit outputs or recovered lazy ai.a(Context)/mj.a.c() providers.

    An absent state leaves this recovered subset disabled. Within a supplied
    state, None models a null provider result and fails only if that header is
    written. Providers consume explicit Android/configuration adapters rather
    than collecting host device data. Network text is distinct from Unicom's
    network_type_code. An output and provider for the same field are exclusive.
    """
    user_agent: str | None = _知乎_api_headers_field(default=None, repr=False)
    network_type: str | None = _知乎_api_headers_field(default=None, repr=False)
    user_agent_provider: _知乎_api_headers_UserAgentProvider | None = _知乎_api_headers_field(default=None, repr=False)
    network_type_provider: _知乎_api_headers_NetworkTypeProvider | None = _知乎_api_headers_field(default=None, repr=False)
    app_metadata_provider: _知乎_api_headers_AppMetadataProvider | None = _知乎_api_headers_field(default=None, repr=False)
    fingerprint_header_provider: _知乎_api_headers_FingerprintHeaderProvider | None = _知乎_api_headers_field(default=None, repr=False)
    cloud_id_provider: _知乎_api_headers_CloudIDProvider | None = _知乎_api_headers_field(default=None, repr=False)
    authorization_provider: _知乎_api_headers_AuthorizationProvider | None = _知乎_api_headers_field(default=None, repr=False)
    device_info_provider: _知乎_api_headers_DeviceInfoHeaderProvider | None = _知乎_api_headers_field(default=None, repr=False)

    def __post_init__(self):
        for name in ('user_agent', 'network_type'):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str)):
                raise TypeError(name + ' must be explicit provider text or None')
        if self.user_agent_provider is not None:
            if not isinstance(self.user_agent_provider, _知乎_api_headers_UserAgentProvider):
                raise TypeError('user_agent_provider must be UserAgentProvider or None')
            if self.user_agent is not None:
                raise ValueError('choose user_agent or user_agent_provider')
        if self.network_type_provider is not None:
            if not isinstance(self.network_type_provider, _知乎_api_headers_NetworkTypeProvider):
                raise TypeError('network_type_provider must be NetworkTypeProvider or None')
            if self.network_type is not None:
                raise ValueError('choose network_type or network_type_provider')
        if self.app_metadata_provider is not None and (not isinstance(self.app_metadata_provider, _知乎_api_headers_AppMetadataProvider)):
            raise TypeError('app_metadata_provider must be AppMetadataProvider or None')
        if self.fingerprint_header_provider is not None and (not isinstance(self.fingerprint_header_provider, _知乎_api_headers_FingerprintHeaderProvider)):
            raise TypeError('fingerprint_header_provider must be FingerprintHeaderProvider or None')
        if self.cloud_id_provider is not None and (not isinstance(self.cloud_id_provider, _知乎_api_headers_CloudIDProvider)):
            raise TypeError('cloud_id_provider must be CloudIDProvider or None')
        if self.authorization_provider is not None and (not isinstance(self.authorization_provider, _知乎_api_headers_AuthorizationProvider)):
            raise TypeError('authorization_provider must be AuthorizationProvider or None')
        if self.device_info_provider is not None and (not isinstance(self.device_info_provider, _知乎_api_headers_DeviceInfoHeaderProvider)):
            raise TypeError('device_info_provider must be DeviceInfoHeaderProvider or None')
_知乎_api_headers_GlobalRuntimeHeaders = GlobalRuntimeHeaders
del GlobalRuntimeHeaders

class AdPreviewProvider:
    """Memory-only input corresponding to the App's static preview String."""

    def __init__(self, value: str | None=None):
        self._lock = _知乎_api_headers_threading.RLock()
        self._value = None
        self.update(value)

    def __repr__(self):
        with self._lock:
            return 'AdPreviewProvider(value_present=' + str(self._value is not None) + ')'

    def value(self) -> str | None:
        with self._lock:
            return self._value

    def update(self, value: str | None):
        if value is not None and (not isinstance(value, str)):
            raise TypeError('ad preview value must be a string or None')
        with self._lock:
            self._value = value
_知乎_api_headers_AdPreviewProvider = AdPreviewProvider
del AdPreviewProvider
_知乎_api_headers__DEFAULT_AD_PREVIEW_PROVIDER = _知乎_api_headers_AdPreviewProvider()

@_知乎_api_headers_dataclass(frozen=True)
class ApiRequestContext:
    """Explicit state for this client's recovered Reader providers."""
    canvas_version: str | None = None
    ad_preference: bool = False
    dns_client_ip_cache: _知乎_api_headers_DnsClientIpCache | None = None
    suger_provider: _知乎_api_headers_SugerProvider | None = None
    recent_pages: _知乎_api_headers_RecentPageQueue | None = None
    msid_provider: _知乎_api_headers_MsIdProvider | None = None
    explore_enabled: bool = False
    unicom_free: bool = False
    network_type_code: int | None = None
    request_signals: _知乎_api_headers_RequestSignalState | None = _知乎_api_headers_field(default=None, repr=False)
    global_runtime_headers: _知乎_api_headers_GlobalRuntimeHeaders | None = _知乎_api_headers_field(default=None, repr=False)
    ad_preview_provider: _知乎_api_headers_AdPreviewProvider | None = _知乎_api_headers_field(default=None, repr=False)

    def __post_init__(self):
        _知乎_api_headers__valid_value(_知乎_api_headers_format_ad_header(self.canvas_version, self.ad_preference))
        if self.ad_preview_provider is not None and (not isinstance(self.ad_preview_provider, _知乎_api_headers_AdPreviewProvider)):
            raise TypeError('ad_preview_provider must be AdPreviewProvider or None')
        if self.dns_client_ip_cache is not None and (not isinstance(self.dns_client_ip_cache, _知乎_api_headers_DnsClientIpCache)):
            raise TypeError('dns_client_ip_cache must be DnsClientIpCache or None')
        if self.suger_provider is not None and (not isinstance(self.suger_provider, _知乎_api_headers_SugerProvider)):
            raise TypeError('suger_provider must be SugerProvider or None')
        if self.recent_pages is not None and (not isinstance(self.recent_pages, _知乎_api_headers_RecentPageQueue)):
            raise TypeError('recent_pages must be RecentPageQueue or None')
        if self.msid_provider is not None and (not isinstance(self.msid_provider, _知乎_api_headers_MsIdProvider)):
            raise TypeError('msid_provider must be MsIdProvider or None')
        if type(self.explore_enabled) is not bool:
            raise TypeError('explore_enabled must be bool')
        if type(self.unicom_free) is not bool:
            raise TypeError('unicom_free must be bool')
        if self.network_type_code is not None:
            if type(self.network_type_code) is not int:
                raise TypeError('network_type_code must be a Java int or None')
            if not -(1 << 31) <= self.network_type_code < 1 << 31:
                raise ValueError('network_type_code is outside the Java int range')
        if self.unicom_free and self.network_type_code is None:
            raise ValueError('enabled unicom_free requires an explicit network_type_code')
        if self.request_signals is not None and (not isinstance(self.request_signals, _知乎_api_headers_RequestSignalState)):
            raise TypeError('request_signals must be RequestSignalState or None')
        if self.global_runtime_headers is not None and (not isinstance(self.global_runtime_headers, _知乎_api_headers_GlobalRuntimeHeaders)):
            raise TypeError('global_runtime_headers must be GlobalRuntimeHeaders or None')
_知乎_api_headers_ApiRequestContext = ApiRequestContext
del ApiRequestContext

def _dns_cache(context: _知乎_api_headers_ApiRequestContext) -> _知乎_api_headers_DnsClientIpCache:
    return context.dns_client_ip_cache if context.dns_client_ip_cache is not None else _知乎_api_headers__DEFAULT_DNS_CLIENT_IP_CACHE
_知乎_api_headers__dns_cache = _dns_cache
del _dns_cache

def _recent_pages(context: _知乎_api_headers_ApiRequestContext) -> _知乎_api_headers_RecentPageQueue:
    return context.recent_pages if context.recent_pages is not None else _知乎_api_headers__DEFAULT_RECENT_PAGES
_知乎_api_headers__recent_pages = _recent_pages
del _recent_pages

def _msid_provider(context: _知乎_api_headers_ApiRequestContext) -> _知乎_api_headers_MsIdProvider:
    return context.msid_provider if context.msid_provider is not None else _知乎_api_headers__DEFAULT_MSID_PROVIDER
_知乎_api_headers__msid_provider = _msid_provider
del _msid_provider

class ApiHeaderMap(dict):
    """String mapping plus ordered extra fields for the stdlib transport.

    Custom transports can inspect extra_header_fields. Converting to a plain
    dict loses those extra occurrences. Only the recovered append headers
    are permitted here; HTTP framing headers cannot be duplicated via this API.
    """

    def __init__(self, headers, extra_header_fields=()):
        super().__init__(headers)
        extras = []
        for name, value in extra_header_fields:
            if name not in ('X-AD', 'X-B3-Traceid', 'X-Client-Ri', 'X-MS-ID'):
                raise ValueError('unsupported repeated API header')
            _知乎_api_headers__valid_value(value)
            extras.append((name, value))
        self.extra_header_fields = tuple(extras)

    @classmethod
    def _from_ordered_fields(cls, fields):
        """Keep the legacy first-value view and the complete wire sequence."""
        result = cls({})
        fields = tuple(fields)
        seen, extras = (set(), [])
        for name, value in fields:
            lowered = name.lower()
            if lowered in seen:
                _知乎_api_headers__valid_value(value)
                extras.append((name, value))
            else:
                result[name] = value
                seen.add(lowered)
        result.extra_header_fields = tuple(extras)
        result.wire_header_items = fields
        return result


    @classmethod
    def from_header_items(cls, fields):
        """Keep the first-value view and every application-header occurrence."""
        fields = tuple(fields)
        for name, value in fields:
            if not isinstance(name, str) or not name:
                raise ValueError('invalid ordered API header name')
            _知乎_api_headers__valid_value(value)
        return cls._from_ordered_fields(fields)

    def copy(self):
        ordered = _知乎_app_protocol__ordered_header_items(self)
        if ordered is not None:
            return type(self).from_header_items(ordered)
        return type(self)(self, self.extra_header_fields)
_知乎_api_headers_ApiHeaderMap = ApiHeaderMap
del ApiHeaderMap

def apply_request_signal_headers(headers, state: _知乎_api_headers_RequestSignalState | None=None, *, sse: bool=False):
    """Global.a's non-SSE signal writes, including its SSID-only fallback.

    The caller supplies provider results. The independent helper has no URL
    gate: the APK tests the request's SSE family tag. Only the all-zero UUID
    is specially cleared from OAID; no UUID syntax validation is invented.
    """
    if state is not None and (not isinstance(state, _知乎_api_headers_RequestSignalState)):
        raise TypeError('state must be RequestSignalState or None')
    if type(sse) is not bool:
        raise TypeError('sse must be bool')
    _ordered_header_items = _知乎_app_protocol__ordered_header_items
    SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
    ordered = _ordered_header_items(headers)
    fields = list(ordered) if ordered is not None else list(headers.items()) + list(headers.extra_header_fields if isinstance(headers, _知乎_api_headers_ApiHeaderMap) else ())
    if not sse:
        if state is None:
            state = _知乎_api_headers_RequestSignalState()
        names = ('ssidkey', 'bssidkey', 'longitude', 'latitude', 'oaid')
        values = []
        for name in names:
            value = getattr(state, name)
            value = '' if value is None else value.strip(''.join(map(chr, range(33))))
            if name == 'oaid' and value == '00000000-0000-0000-0000-000000000000':
                value = ''
            values.append(value)
        for name, value in zip(names, values):
            try:
                _知乎_api_headers__valid_value(value)
            except ValueError:
                if name != 'ssidkey':
                    raise
                value = ''
            fields = [(key, old) for key, old in fields if key.lower() != name]
            fields.append((name, value))
    if isinstance(headers, _知乎_api_headers_ApiHeaderMap):
        return _知乎_api_headers_ApiHeaderMap._from_ordered_fields(fields)
    if ordered is not None:
        return SignedHeaderMap(fields)
    return dict(fields)
_知乎_api_headers_apply_request_signal_headers = apply_request_signal_headers
del apply_request_signal_headers

def apply_global_conditional_headers(headers, context: _知乎_api_headers_ApiRequestContext | None=None, *, api_family: bool=True, url: str | None=None):
    """Recovered Global.c and selected Global.a writes; no helper URL test.

    Global registers Unicom for every family and explore for API-family only.
    The saved 11.17 build has DIMENSION=none and preference default=false, so
    both explicit provider switches default off. Code 0 still satisfies != 1.
    An explicit GlobalRuntimeHeaders enables Global.a's unconditional UA and
    original-request-empty network writes. An app_metadata_provider additionally
    enables the six original-request-empty metadata writes in source order.
    A fingerprint_header_provider then reads 82 and 81 separately, overwriting
    existing fields only for nonempty raw outputs, without a TFraud gate.
    A cloud_id_provider next reads the cached ordinary CloudID and overwrites
    x-udid on raw nonempty output. An authorization_provider is consulted only
    when the last original Authorization value is null/empty, after CloudID.
    A device_info_provider then evaluates the supplied URL and reads its cached
    snapshot unconditionally. URL match, an empty original x-at-df-if and a
    nonempty snapshot gate debug/log/header work, before the later signal tail.
    Inputs represent OkHttp-stored header values, before these writes.
    """
    if context is None:
        context = _知乎_api_headers_ApiRequestContext()
    if not isinstance(context, _知乎_api_headers_ApiRequestContext):
        raise TypeError('api_context must be ApiRequestContext or None')
    if type(api_family) is not bool:
        raise TypeError('api_family must be bool')
    _ordered_header_items = _知乎_app_protocol__ordered_header_items
    SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
    ordered = _ordered_header_items(headers)
    fields = list(ordered) if ordered is not None else list(headers.items()) + list(headers.extra_header_fields if isinstance(headers, _知乎_api_headers_ApiHeaderMap) else ())
    original_fields = tuple(fields)
    if context.unicom_free and context.network_type_code != 1:
        fields = [(name, value) for name, value in fields if name.lower() != 'x-traffic-free']
        fields.append(('X-Traffic-Free', 'unicom'))
    runtime = context.global_runtime_headers if api_family else None
    if runtime is not None:
        user_agent = runtime.user_agent_provider.get() if runtime.user_agent_provider is not None else runtime.user_agent
        _知乎_api_headers__valid_value(user_agent)
        fields = [(name, value) for name, value in fields if name.lower() != 'user-agent']
        fields.append(('User-Agent', user_agent.strip(' \t')))
    metadata = runtime.app_metadata_provider if runtime is not None else None

    def write_metadata(name, method):
        nonlocal fields
        existing = next((value for key, value in reversed(original_fields) if key.lower() == name), None)
        if existing is None or existing == '':
            value = getattr(metadata, method)()
            _知乎_api_headers__valid_value(value)
            fields = [(key, text) for key, text in fields if key.lower() != name]
            fields.append((name, value.strip(' \t')))
    if metadata is not None:
        write_metadata('x-api-version', 'api_version')
        write_metadata('x-app-version', 'app_version')
    if api_family and context.explore_enabled:
        existing = next((value for name, value in reversed(original_fields) if name.lower() == 'x-explore-version'), None)
        if existing is None or existing == '':
            fields = [(name, value) for name, value in fields if name.lower() != 'x-explore-version']
            fields.append(('x-explore-version', '1.0'))
    if metadata is not None:
        write_metadata('x-app-za', 'app_za')
        write_metadata('x-app-bundleid', 'bundle_id')
        write_metadata('x-app-flavor', 'flavor')
        write_metadata('x-app-build', 'app_build')
    if runtime is not None:
        existing = next((value for name, value in reversed(original_fields) if name.lower() == 'x-network-type'), None)
        if existing is None or existing == '':
            network_type = runtime.network_type_provider.get() if runtime.network_type_provider is not None else runtime.network_type
            _知乎_api_headers__valid_value(network_type)
            fields = [(name, value) for name, value in fields if name.lower() != 'x-network-type']
            fields.append(('x-network-type', network_type.strip(' \t')))
        fingerprint = runtime.fingerprint_header_provider
        if fingerprint is not None:
            for name, method in (('X-ZST-82', 'zst82'), ('X-ZST-81', 'zst81')):
                value = getattr(fingerprint, method)()
                if value is not None and value != '':
                    _知乎_api_headers__valid_value(value)
                    fields = [(key, text) for key, text in fields if key.lower() != name.lower()]
                    fields.append((name, value.strip(' \t')))
        if runtime.cloud_id_provider is not None:
            value = runtime.cloud_id_provider.get()
            if value is not None and value != '':
                _知乎_api_headers__valid_value(value)
                fields = [(key, text) for key, text in fields if key.lower() != 'x-udid']
                fields.append(('x-udid', value.strip(' \t')))
        if runtime.authorization_provider is not None:
            existing = next((value for key, value in reversed(original_fields) if key.lower() == 'authorization'), None)
            if existing is None or existing == '':
                value = runtime.authorization_provider.get()
                _知乎_api_headers__valid_value(value)
                fields = [(key, text) for key, text in fields if key.lower() != 'authorization']
                fields.append(('Authorization', value.strip(' \t')))
        device_info = runtime.device_info_provider
        if device_info is not None:
            existing = next((value for key, value in reversed(original_fields) if key.lower() == 'x-at-df-if'), None)
            matched = device_info.matches_url(url)
            value = device_info.cached_value()
            if matched and (existing is None or str.__len__(existing) == 0) and (value is not None) and (str.__len__(value) != 0):
                if device_info.debug_enabled():
                    device_info.log_header(value)
                raw_text = ''.join((value,))
                _知乎_api_headers__valid_value(raw_text)
                fields = [(key, text) for key, text in fields if key.lower() != 'x-at-df-if']
                fields.append(('x-at-df-if', str.strip(raw_text, ' \t')))
    if isinstance(headers, _知乎_api_headers_ApiHeaderMap):
        return _知乎_api_headers_ApiHeaderMap._from_ordered_fields(fields)
    if ordered is not None:
        return SignedHeaderMap(fields)
    return dict(fields)
_知乎_api_headers_apply_global_conditional_headers = apply_global_conditional_headers
del apply_global_conditional_headers

def apply_page_header(url: str, headers, recent_pages: _知乎_api_headers_RecentPageQueue):
    """Global.b's literal host suffix and nonempty recent-page replacement.

    URLs at this boundary already follow the caller's HTTP URL canonicalization
    contract. This function neither resolves a host nor generates a page ID.
    """
    if not isinstance(recent_pages, _知乎_api_headers_RecentPageQueue):
        raise TypeError('recent_pages must be RecentPageQueue')
    _ordered_header_items = _知乎_app_protocol__ordered_header_items
    result = dict(headers)
    extras = headers.extra_header_fields if isinstance(headers, _知乎_api_headers_ApiHeaderMap) else ()
    ordered = _ordered_header_items(headers)
    if ordered is None and isinstance(headers, _知乎_api_headers_ApiHeaderMap):
        ordered = tuple(headers.items()) + extras
    replaced_page = False
    host = _知乎_api_headers_urlsplit(url).hostname
    if host and host.endswith('zhihu.com'):
        recent = recent_pages.get_recent_page()
        page_id = recent.page_id if recent is not None else None
        if page_id:
            _知乎_api_headers__valid_value(page_id)
            result = {name: value for name, value in result.items() if name.lower() != 'x-page-id'}
            result['X-PAGE-ID'] = page_id.strip(' \t')
            replaced_page = True
    if ordered is not None:
        SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
        fields = tuple(ordered)
        if replaced_page:
            fields = tuple(((name, value) for name, value in fields if name.lower() != 'x-page-id'))
            fields += (('X-PAGE-ID', result['X-PAGE-ID']),)
        if isinstance(headers, _知乎_api_headers_ApiHeaderMap):
            carrier = _知乎_api_headers_ApiHeaderMap({})
            carrier.update(result)
            carrier.extra_header_fields = tuple(((name, value) for name, value in extras if not replaced_page or name.lower() != 'x-page-id'))
            carrier.wire_header_items = fields
            return carrier
        return SignedHeaderMap(fields)
    return _知乎_api_headers_ApiHeaderMap(result, extras) if isinstance(headers, _知乎_api_headers_ApiHeaderMap) else result
_知乎_api_headers_apply_page_header = apply_page_header
del apply_page_header

def _launch_ad_fields(fields, context: _知乎_api_headers_ApiRequestContext, *, default_suger_provider=None, default_cloud_id=None):
    """Apply the recovered LaunchAd header writes within its Exception catch."""
    fields = list(fields)
    try:
        preview_provider = context.ad_preview_provider if context.ad_preview_provider is not None else _知乎_api_headers__DEFAULT_AD_PREVIEW_PROVIDER
        first_preview = preview_provider.value()
        if first_preview is not None and first_preview != '':
            preview = preview_provider.value()
            _知乎_api_headers__valid_value(preview)
            fields = [(name, value) for name, value in fields if name.lower() != 'x-ad-preview']
            fields.append(('x-ad-preview', preview.strip(' \t')))
        provider = context.suger_provider if context.suger_provider is not None else default_suger_provider
        existing_suger = next((value for name, value in reversed(fields) if name.lower() == 'x-suger'), None)
        if isinstance(existing_suger, str):
            existing_suger = existing_suger.strip(' \t')
        if provider is not None and (not existing_suger):
            suger = provider.value() if context.suger_provider is not None else provider.value(cloud_id=default_cloud_id)
            if suger:
                _知乎_api_headers__valid_value(suger)
                fields = [(name, value) for name, value in fields if name.lower() != 'x-suger']
                fields.append(('X-SUGER', suger.strip(' \t')))
        ad = _知乎_api_headers_format_ad_header(context.canvas_version, context.ad_preference)
        fields = [(name, value) for name, value in fields if name.lower() != 'x-ad']
        fields.append(('X-AD', ad))
    except Exception:
        pass
    return fields
_知乎_api_headers__launch_ad_fields = _launch_ad_fields
del _launch_ad_fields

def decorate_reader_headers(url: str, headers, context: _知乎_api_headers_ApiRequestContext | None=None, *, default_suger_provider=None, default_cloud_id: str | None=None):
    """Apply the recovered subset at this Reader API-family boundary.

    The Reader client calls this before SignInterceptor. In particular, a filled
    x-app-version participates in the signature preimage. Bootstrap clients are
    not decorated, and this stage does not encode or encrypt the request body.
    """
    if context is None:
        context = _知乎_api_headers_ApiRequestContext()
    if not isinstance(context, _知乎_api_headers_ApiRequestContext):
        raise TypeError('api_context must be ApiRequestContext or None')
    if default_suger_provider is not None and (not isinstance(default_suger_provider, _知乎_api_headers_SugerProvider)):
        raise TypeError('default_suger_provider must be SugerProvider or None')
    if default_cloud_id is not None and (not isinstance(default_cloud_id, str)):
        raise TypeError('default_cloud_id must be actual session text or None')
    _ordered_header_items = _知乎_app_protocol__ordered_header_items
    SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
    parsed = _知乎_api_headers_urlsplit(url)
    api_boundary = parsed.scheme == 'https' and parsed.hostname == 'api.zhihu.com' and (parsed.port in (None, 443))
    if api_boundary:
        ordered = _ordered_header_items(headers)
        fields = list(ordered) if ordered is not None else list(headers.items()) + list(headers.extra_header_fields if isinstance(headers, _知乎_api_headers_ApiHeaderMap) else ())
        fields.append(('X-B3-Traceid', _知乎_api_headers_uuid.uuid4().hex))
        client_ip_long = _知乎_api_headers__dns_cache(context).last_client_ip_long
        if client_ip_long > 0:
            fields.append(('X-Client-Ri', str(client_ip_long)))
        headers = SignedHeaderMap(fields) if ordered is not None and (not isinstance(headers, _知乎_api_headers_ApiHeaderMap)) else _知乎_api_headers_ApiHeaderMap._from_ordered_fields(fields)
    global_headers = _知乎_api_headers_apply_global_conditional_headers(headers, context, api_family=True, url=url)
    if api_boundary:
        global_headers = _知乎_api_headers_apply_request_signal_headers(global_headers, context.request_signals)
    page_headers = _知乎_api_headers_apply_page_header(url, global_headers, _知乎_api_headers__recent_pages(context))
    if not api_boundary:
        return page_headers
    ordered = _ordered_header_items(page_headers)
    fields = list(ordered) if ordered is not None else list(page_headers.items()) + list(page_headers.extra_header_fields if isinstance(page_headers, _知乎_api_headers_ApiHeaderMap) else ())
    msid = _知乎_api_headers__msid_provider(context).cached_value
    if msid:
        _知乎_api_headers__valid_value(msid)
        fields.append(('X-MS-ID', msid.strip(' \t')))
    fields = _知乎_api_headers__launch_ad_fields(fields, context, default_suger_provider=default_suger_provider, default_cloud_id=default_cloud_id)
    fields.append(('X-AD', _知乎_api_headers_format_ad_header(context.canvas_version, context.ad_preference)))
    if ordered is not None and (not isinstance(page_headers, _知乎_api_headers_ApiHeaderMap)):
        return SignedHeaderMap(fields)
    return _知乎_api_headers_ApiHeaderMap._from_ordered_fields(fields)
_知乎_api_headers_decorate_reader_headers = decorate_reader_headers
del decorate_reader_headers

# ===== 知乎协议：app_login =====

"""Pure preparation of the inspected Android 11.17 account protocol.

Builders perform no network or account-store access. A caller explicitly sends
the returned request through the App-compatible transport. Login signatures use
HMAC-SHA1 separately from the transport's X-Zse-96 signature.
"""
from collections.abc import Iterable as _知乎_app_login_Iterable, Mapping as _知乎_app_login_Mapping
from dataclasses import dataclass as _知乎_app_login_dataclass, field as _知乎_app_login_field
import hashlib as _知乎_app_login_hashlib
import hmac as _知乎_app_login_hmac
import math as _知乎_app_login_math
from types import MappingProxyType as _知乎_app_login_MappingProxyType
import time as _知乎_app_login_time
import unicodedata as _知乎_app_login_unicodedata
_知乎_app_login_API_ORIGIN = 'https://api.zhihu.com'
_知乎_app_login_ACCOUNT_BASE = _知乎_app_login_API_ORIGIN + '/api/account/prod'
_知乎_app_login_DEFAULT_CLIENT_ID = '8d5227e0aaaa4797a763ac64e0c3b8'
_知乎_app_login_DEFAULT_CLIENT_SECRET = 'ecbefbf6b17e47ecb9035107866380'

class LoginError(ValueError):
    """A fixed diagnostic that never includes a request or server message."""

    def __init__(self, reason: str, *, http_status: int | None=None, error_code: int | None=None,
                 stage: str='account', cause_reason: str | None=None, business_status: int | None=None):
        super().__init__('App login protocol request or response was rejected')
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code
        self.stage = stage
        self.cause_reason = cause_reason or reason
        self.business_status = business_status
_知乎_app_login_LoginError = LoginError
del LoginError

def _string(value, *, allow_empty: bool=False, reason: str='invalid_input') -> str:
    if not isinstance(value, str) or (not allow_empty and (not value)):
        raise _知乎_app_login_LoginError(reason)
    return value
_知乎_app_login__string = _string
del _string

def _java_utf8(value: str) -> bytes:
    """Java UTF-8 output, joining surrogate pairs and replacing broken units."""
    result = bytearray()
    position = 0
    while position < len(value):
        code = ord(value[position])
        position += 1
        if 55296 <= code <= 56319:
            if position < len(value) and 56320 <= ord(value[position]) <= 57343:
                code = 65536 + (code - 55296 << 10) + ord(value[position]) - 56320
                position += 1
            else:
                code = ord('?')
        elif 56320 <= code <= 57343:
            code = ord('?')
        result.extend(chr(code).encode('utf-8'))
    return bytes(result)
_知乎_app_login__java_utf8 = _java_utf8
del _java_utf8

def _quote_form(value: str) -> str:
    allowed = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789*-._'
    return ''.join((chr(byte) if byte in allowed else f'%{byte:02X}' for byte in _知乎_app_login__java_utf8(value)))
_知乎_app_login__quote_form = _quote_form
del _quote_form

def encode_form(fields: _知乎_app_login_Mapping[str, str | None] | _知乎_app_login_Iterable[tuple[str, str | None]]) -> bytes:
    """Preserve supplied field order and omit null Retrofit Field values."""
    pairs = fields.items() if isinstance(fields, _知乎_app_login_Mapping) else fields
    encoded = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise _知乎_app_login_LoginError('invalid_form')
        name, value = pair
        _知乎_app_login__string(name, reason='invalid_form')
        if value is None:
            continue
        _知乎_app_login__string(value, allow_empty=True, reason='invalid_form')
        encoded.append(_知乎_app_login__quote_form(name) + '=' + _知乎_app_login__quote_form(value))
    return '&'.join(encoded).encode('ascii')
_知乎_app_login_encode_form = encode_form
del encode_form

@_知乎_app_login_dataclass(frozen=True)
class LoginRequest:
    method: str
    url: str
    body: bytes | None = _知乎_app_login_field(repr=False)
    encrypt_body: bool = False

    @property
    def headers(self) -> dict[str, str]:
        result = {'Accept': 'application/json'}
        if self.method == 'POST':
            result['Content-Type'] = 'application/x-www-form-urlencoded'
        return result
_知乎_app_login_LoginRequest = LoginRequest
del LoginRequest

def _request(path: str, fields=(), *, method: str='POST', encrypt: bool=True) -> _知乎_app_login_LoginRequest:
    body = None if method == 'GET' else _知乎_app_login_encode_form(fields)
    return _知乎_app_login_LoginRequest(method, _知乎_app_login_API_ORIGIN + path, body, encrypt)
_知乎_app_login__request = _request
del _request

def _timestamp(value: int | str | None) -> str:
    if value is None:
        return str(_知乎_app_login_time.time_ns() // 1000000000)
    if type(value) is int and value >= 0:
        return str(value)
    if isinstance(value, str) and value and value.isascii() and value.isdecimal():
        return value
    raise _知乎_app_login_LoginError('invalid_timestamp')
_知乎_app_login__timestamp = _timestamp
del _timestamp

def calculate_login_signature(grant_type: str, client_id: str, source: str, timestamp: int | str, client_secret: str) -> str:
    """Official lowercase HMAC-SHA1(grant+client+package+seconds)."""
    values = [_知乎_app_login__string(value) for value in (grant_type, client_id, source, client_secret)]
    grant_type, client_id, source, client_secret = values
    stamp = _知乎_app_login__timestamp(timestamp)
    return _知乎_app_login_hmac.new(_知乎_app_login__java_utf8(client_secret), _知乎_app_login__java_utf8(grant_type + client_id + source + stamp), _知乎_app_login_hashlib.sha1).hexdigest()
_知乎_app_login_calculate_login_signature = calculate_login_signature
del calculate_login_signature

def authorisation_fields(grant_type: str, *, username: str | None=None, password: str | None=None, digits: str | None=None, refresh_token: str | None=None, app_scene: str | None=None, timestamp: int | str | None=None, client_id: str | None=_知乎_app_login_DEFAULT_CLIENT_ID, client_secret: str | None=_知乎_app_login_DEFAULT_CLIENT_SECRET, source: str='com.zhihu.android') -> dict[str, str]:
    if grant_type not in ('password', 'digits', 'refresh_token', 'refresh_token_direct'):
        raise _知乎_app_login_LoginError('unsupported_grant')
    _知乎_app_login__string(client_id, reason='client_credentials_unavailable')
    _知乎_app_login__string(client_secret, reason='client_credentials_unavailable')
    _知乎_app_login__string(source)
    stamp = _知乎_app_login__timestamp(timestamp)
    fields = {'client_id': client_id, 'source': source, 'signature': _知乎_app_login_calculate_login_signature(grant_type, client_id, source, stamp, client_secret), 'timestamp': stamp, 'grant_type': grant_type}
    if grant_type in ('password', 'digits'):
        fields['username'] = _知乎_app_login__string(username)
        if grant_type == 'password':
            fields['password'] = _知乎_app_login__string(password)
        else:
            fields['digits'] = _知乎_app_login__string(digits)
            if app_scene is not None:
                fields['app_scene'] = _知乎_app_login__string(app_scene, allow_empty=True)
    else:
        fields['refresh_token'] = _知乎_app_login__string(refresh_token)
    if grant_type == 'digits':
        order = ('app_scene', 'grant_type', 'signature', 'digits', 'source', 'client_id', 'timestamp', 'username')
    elif grant_type == 'password':
        order = ('password', 'grant_type', 'signature', 'source', 'client_id', 'timestamp', 'username')
    else:
        order = ('refresh_token', 'grant_type', 'signature', 'source', 'client_id', 'timestamp')
    return {key: fields[key] for key in order if key in fields}
_知乎_app_login_authorisation_fields = authorisation_fields
del authorisation_fields

def format_login_phone(number: str, country_code: str='+86') -> str:
    """Match the UI region+number join; preserve an already complete number."""
    _知乎_app_login__string(number)
    _知乎_app_login__string(country_code)
    if not country_code.startswith('+') or not country_code[1:].isascii() or (not country_code[1:].isdecimal()):
        raise _知乎_app_login_LoginError('invalid_phone')
    if number.startswith('+'):
        if not number[1:].isascii() or not number[1:].isdecimal():
            raise _知乎_app_login_LoginError('invalid_phone')
        return number
    if not number.isascii() or not number.isdecimal():
        raise _知乎_app_login_LoginError('invalid_phone')
    return country_code + number
_知乎_app_login_format_login_phone = format_login_phone
del format_login_phone

def build_sms_request(phone_no: str, *, sms_type: str | None=None) -> _知乎_app_login_LoginRequest:
    return _知乎_app_login__request('/api/account/prod/sms/digits', (('phone_no', _知乎_app_login__string(phone_no)), ('sms_type', sms_type)))
_知乎_app_login_build_sms_request = build_sms_request
del build_sms_request

def build_auth_digits_request(username: str, *, sms_type: str | None=None, client_id: str | None=_知乎_app_login_DEFAULT_CLIENT_ID) -> _知乎_app_login_LoginRequest:
    _知乎_app_login__string(client_id, reason='client_credentials_unavailable')
    return _知乎_app_login__request('/api/account/prod/auth/digits', (('username', _知乎_app_login__string(username)), ('sms_type', sms_type), ('client_id', client_id)))
_知乎_app_login_build_auth_digits_request = build_auth_digits_request
del build_auth_digits_request

def build_validate_digits(phone_no: str, digits: str) -> _知乎_app_login_LoginRequest:
    return _知乎_app_login__request('/api/account/prod/validate/digits', (('phone_no', _知乎_app_login__string(phone_no)), ('digits', _知乎_app_login__string(digits))))
_知乎_app_login_build_validate_digits = build_validate_digits
del build_validate_digits

def build_password_login(username: str, password: str, *, timestamp: int | str | None=None, client_id: str | None=_知乎_app_login_DEFAULT_CLIENT_ID, client_secret: str | None=_知乎_app_login_DEFAULT_CLIENT_SECRET, source: str='com.zhihu.android') -> _知乎_app_login_LoginRequest:
    fields = _知乎_app_login_authorisation_fields('password', username=username, password=password, timestamp=timestamp, client_id=client_id, client_secret=client_secret, source=source)
    return _知乎_app_login__request('/api/account/prod/sign_in', fields)
_知乎_app_login_build_password_login = build_password_login
del build_password_login

def build_sms_login(username: str, digits: str, *, app_scene: str | None=None, timestamp: int | str | None=None, client_id: str | None=_知乎_app_login_DEFAULT_CLIENT_ID, client_secret: str | None=_知乎_app_login_DEFAULT_CLIENT_SECRET, source: str='com.zhihu.android') -> _知乎_app_login_LoginRequest:
    fields = _知乎_app_login_authorisation_fields('digits', username=username, digits=digits, app_scene=app_scene, timestamp=timestamp, client_id=client_id, client_secret=client_secret, source=source)
    return _知乎_app_login__request('/api/account/prod/sign_in', fields)
_知乎_app_login_build_sms_login = build_sms_login
del build_sms_login

def build_refresh_login(refresh_token: str, *, direct: bool=False, timestamp: int | str | None=None, client_id: str | None=_知乎_app_login_DEFAULT_CLIENT_ID, client_secret: str | None=_知乎_app_login_DEFAULT_CLIENT_SECRET, source: str='com.zhihu.android') -> _知乎_app_login_LoginRequest:
    if type(direct) is not bool:
        raise _知乎_app_login_LoginError('invalid_input')
    fields = _知乎_app_login_authorisation_fields('refresh_token_direct' if direct else 'refresh_token', refresh_token=refresh_token, timestamp=timestamp, client_id=client_id, client_secret=client_secret, source=source)
    return _知乎_app_login__request('/api/account/prod/sign_in', fields)
_知乎_app_login_build_refresh_login = build_refresh_login
del build_refresh_login

def build_logout_request(access_token: str, *, use_refresh_direct_sign: bool=False) -> _知乎_app_login_LoginRequest:
    if type(use_refresh_direct_sign) is not bool:
        raise _知乎_app_login_LoginError('invalid_input')
    return _知乎_app_login__request('/api/account/prod/client_logout', (('token', _知乎_app_login__string(access_token)), ('use_refresh_direct_sign', '1' if use_refresh_direct_sign else '0')))
_知乎_app_login_build_logout_request = build_logout_request
del build_logout_request

def build_check_environment(refresh_token: str) -> _知乎_app_login_LoginRequest:
    return _知乎_app_login__request('/api/account/prod/sign_in/environment', (('refresh_token', _知乎_app_login__string(refresh_token)),))
_知乎_app_login_build_check_environment = build_check_environment
del build_check_environment

def build_captcha_request(operation: str, input_text: str | None=None) -> _知乎_app_login_LoginRequest:
    if operation == 'check':
        return _知乎_app_login__request('/captcha', method='GET', encrypt=False)
    if operation == 'get':
        return _知乎_app_login__request('/captcha', method='PUT', encrypt=False)
    if operation == 'verify':
        return _知乎_app_login__request('/captcha', (('input_text', _知乎_app_login__string(input_text)),), encrypt=False)
    raise _知乎_app_login_LoginError('unsupported_captcha_operation')
_知乎_app_login_build_captcha_request = build_captcha_request
del build_captcha_request

def _now(value: int | float | None) -> float:
    if value is None:
        return _知乎_app_login_time.time()
    if type(value) not in (int, float) or not _知乎_app_login_math.isfinite(value) or value < 0:
        raise _知乎_app_login_LoginError('invalid_time')
    return float(value)
_知乎_app_login__now = _now
del _now

def _header_value(value, *, cookie: bool=False) -> str:
    _知乎_app_login__string(value, reason='invalid_session_response')
    if any((ord(char) <= 32 or ord(char) >= 127 for char in value)):
        raise _知乎_app_login_LoginError('invalid_session_response')
    if cookie and any((char in value for char in (';', ',', '"', '\\'))):
        raise _知乎_app_login_LoginError('invalid_session_response')
    return value
_知乎_app_login__header_value = _header_value
del _header_value

def _optional_account_uid(value) -> str | None:
    """Token.uid 对应 People.id 原始字符串；不数字化或跨字段填充。"""
    if type(value) is not str or not value.strip() or len(value) > 512:
        return None
    try:
        if len(value.encode('utf-8')) > 512:
            return None
    except UnicodeError:
        return None
    if any((_知乎_app_login_unicodedata.category(char) in {'Cc', 'Cf', 'Cs'} for char in value)):
        return None
    return value
_知乎_app_login__optional_account_uid = _optional_account_uid
del _optional_account_uid

def _same_account_uid(left, right) -> bool:
    """原身份直接比较；仅 ASCII 忽略大小写，拒绝 Unicode 扩展折叠碰撞。"""
    if (_知乎_app_login__optional_account_uid(left) is None
            or _知乎_app_login__optional_account_uid(right) is None):
        return False
    return left == right or (left.isascii() and right.isascii() and left.lower() == right.lower())
_知乎_app_login__same_account_uid = _same_account_uid
del _same_account_uid

def _optional_account_user_id(value) -> int | None:
    """兼容官方 Long 的十进制字符串；统一为正 long，不接受布尔或浮点。"""
    if type(value) is str:
        if len(value) > 64:
            return None
        digits = value.strip(" \t\r\n\f\v")
        if not digits or not digits.isascii() or not digits.isdecimal():
            return None
        value = int(digits)
    return value if type(value) is int and 0 < value < 1 << 63 else None
_知乎_app_login__optional_account_user_id = _optional_account_user_id
del _optional_account_user_id

@_知乎_app_login_dataclass(frozen=True)
class AccountSession:
    access_token: str = _知乎_app_login_field(repr=False)
    refresh_token: str | None = _知乎_app_login_field(default=None, repr=False)
    cookies: _知乎_app_login_Mapping[str, str] = _知乎_app_login_field(default_factory=dict, repr=False)
    expires_in: int | None = None
    received_at: float = _知乎_app_login_field(default_factory=_知乎_app_login_time.time)
    verification_present: bool = False
    uid: str = _知乎_app_login_field(default='', repr=False)
    user_id: int | None = _知乎_app_login_field(default=None, repr=False)

    def __post_init__(self):
        _知乎_app_login__header_value(self.access_token)
        if self.refresh_token is not None:
            _知乎_app_login__header_value(self.refresh_token)
        if self.expires_in is not None and (type(self.expires_in) is not int or self.expires_in < 0):
            raise _知乎_app_login_LoginError('invalid_session_response')
        _知乎_app_login__now(self.received_at)
        if type(self.verification_present) is not bool or not isinstance(self.cookies, _知乎_app_login_Mapping):
            raise _知乎_app_login_LoginError('invalid_session_response')
        copied = {}
        for name, value in self.cookies.items():
            if name not in ('q_c0', 'z_c0'):
                raise _知乎_app_login_LoginError('invalid_session_response')
            copied[name] = _知乎_app_login__header_value(value, cookie=True)
        object.__setattr__(self, 'cookies', _知乎_app_login_MappingProxyType(copied))
        if self.uid != '' and _知乎_app_login__optional_account_uid(self.uid) is None:
            raise _知乎_app_login_LoginError('invalid_session_response')
        if self.user_id is not None:
            normalized = _知乎_app_login__optional_account_user_id(self.user_id)
            if normalized is None:
                raise _知乎_app_login_LoginError('invalid_session_response')
            object.__setattr__(self, 'user_id', normalized)

    @classmethod
    def from_response(cls, payload: _知乎_app_login_Mapping, *, now: int | float | None=None) -> '_知乎_app_login_AccountSession':
        if not isinstance(payload, _知乎_app_login_Mapping):
            raise _知乎_app_login_LoginError('invalid_session_response')
        if payload.get('error'):
            error = payload['error']
            code = error.get('code') if isinstance(error, _知乎_app_login_Mapping) else None
            raise _知乎_app_login_LoginError('api_error', error_code=code if type(code) is int else None)
        access_token = _知乎_app_login__header_value(payload.get('access_token'))
        refresh_token = payload.get('refresh_token')
        if refresh_token is not None:
            _知乎_app_login__header_value(refresh_token)
        token_type = payload.get('token_type')
        if token_type is not None and (not isinstance(token_type, str)):
            raise _知乎_app_login_LoginError('invalid_session_response')
        lifetime = payload.get('expires_in')
        if lifetime is not None and (type(lifetime) is not int or lifetime < 0):
            raise _知乎_app_login_LoginError('invalid_session_response')
        cookie_object = payload.get('cookie')
        cookies = {}
        if cookie_object is not None:
            if not isinstance(cookie_object, _知乎_app_login_Mapping):
                raise _知乎_app_login_LoginError('invalid_session_response')
            for name in ('q_c0', 'z_c0'):
                value = cookie_object.get(name)
                if value is not None:
                    cookies[name] = _知乎_app_login__header_value(value, cookie=True)
        verification = payload.get('verification')
        if verification is not None and (not isinstance(verification, _知乎_app_login_Mapping)):
            raise _知乎_app_login_LoginError('invalid_session_response')
        uid = payload.get('uid', '')
        user_id = payload.get('user_id')
        if 'uid' in payload and _知乎_app_login__optional_account_uid(uid) is None:
            raise _知乎_app_login_LoginError('invalid_session_response')
        if 'user_id' in payload:
            user_id = _知乎_app_login__optional_account_user_id(user_id)
            if user_id is None:
                raise _知乎_app_login_LoginError('invalid_session_response')
        return cls(access_token, refresh_token, cookies, lifetime, _知乎_app_login__now(now), verification is not None, uid, user_id)

    def headers(self) -> dict[str, str]:
        result = {'Authorization': 'Bearer ' + self.access_token}
        if self.cookies:
            result['Cookie'] = '; '.join((name + '=' + self.cookies[name] for name in ('z_c0', 'q_c0') if name in self.cookies))
        return result

    def is_expired(self, *, now: int | float | None=None) -> bool | None:
        if self.expires_in is None:
            return None
        return _知乎_app_login__now(now) >= self.received_at + self.expires_in

    def metadata(self, *, now: int | float | None=None) -> dict:
        expired = self.is_expired(now=now)
        return {'authenticated': expired is not True, 'expired': expired, 'refresh_available': self.refresh_token is not None, 'received_at': self.received_at, 'expires_in': self.expires_in, 'expiry_known': self.expires_in is not None, 'cookie_names': tuple(sorted(self.cookies)), 'verification_present': self.verification_present}
_知乎_app_login_AccountSession = AccountSession
del AccountSession

# ===== 知乎协议：fingerprint_protocol =====

"""Pure wire encoding for the fingerprint SDK's /zst/events/d or /s request.

This module does not collect/fabricate Android metadata, select the TFraud
branch, or contact the service. Pass metadata actually appropriate for the
server-selected mode. It never claims a locally constructed value is st_ruid.
"""
import base64 as _知乎_fingerprint_protocol_base64
import hashlib as _知乎_fingerprint_protocol_hashlib
import hmac as _知乎_fingerprint_protocol_hmac
import json as _知乎_fingerprint_protocol_json
from dataclasses import dataclass as _知乎_fingerprint_protocol_dataclass
_知乎_fingerprint_protocol_encrypt_cbc = _知乎_aes_cbc_encrypt_cbc
_知乎_fingerprint_protocol_DEFAULT_SIGN_KEY = 'F1LiufZpstUlhDjSGu8PrgRQWyLd1d9E'
_知乎_fingerprint_protocol_DEFAULT_AES_KEY = b'8pf7FMb1hwkFj9ue7kqwnm84azWd5rE6'
_知乎_fingerprint_protocol_CONTENT_TYPE = 'application/x-www-form-urlencoded'

@_知乎_fingerprint_protocol_dataclass(frozen=True)
class FingerprintRequest:
    body: bytes
    headers: dict[str, str]
_知乎_fingerprint_protocol_FingerprintRequest = FingerprintRequest
del FingerprintRequest

def android_base64_urlsafe(data: bytes) -> str:
    """Android Base64 flags=8: URL-safe, padding, LF at 76 columns and EOF.

    Flags=8 is deliberately different from flags=10 (URL_SAFE|NO_WRAP).
    """
    if not isinstance(data, bytes):
        raise TypeError('data must be bytes')
    return _知乎_fingerprint_protocol_base64.encodebytes(data).translate(bytes.maketrans(b'+/', b'-_')).decode('ascii')
_知乎_fingerprint_protocol_android_base64_urlsafe = android_base64_urlsafe
del android_base64_urlsafe

def encode_payload(metadata_json: str | bytes, *, aes_key: bytes=_知乎_fingerprint_protocol_DEFAULT_AES_KEY) -> str:
    """Reproduce j.s.g(): URL-safe base64 -> '=' alignment -> AES -> base64.

    Input JSON formatting is kept exactly as provided. The first Base64's LF
    characters count toward the 16-byte alignment and must not be stripped.
    """
    if isinstance(metadata_json, str):
        data = metadata_json.encode('utf-8')
    elif isinstance(metadata_json, bytes):
        data = metadata_json
    else:
        raise TypeError('metadata_json must be a string or bytes')
    if not data:
        raise ValueError('metadata_json must not be empty')
    encoded = _知乎_fingerprint_protocol_android_base64_urlsafe(data).encode('ascii')
    aligned = encoded + b'=' * (-len(encoded) % 16)
    encrypted = _知乎_fingerprint_protocol_encrypt_cbc(aligned, aes_key, aes_key[:16])
    return _知乎_fingerprint_protocol_android_base64_urlsafe(encrypted)
_知乎_fingerprint_protocol_encode_payload = encode_payload
del encode_payload

def signature_input(body: str, *, app_id: str, platform_id: str, timestamp_ms: int, udid: str | None=None, st_ruid: str | None=None) -> bytes:
    """Reproduce j.s.B/h's concatenation without any separators."""
    if not isinstance(body, str) or not isinstance(app_id, str) or (not isinstance(platform_id, str)):
        raise TypeError('body, app_id and platform_id must be strings')
    if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int):
        raise TypeError('timestamp_ms must be an integer')
    if udid is not None and (not isinstance(udid, str)):
        raise TypeError('udid must be a string or None')
    if st_ruid is not None and (not isinstance(st_ruid, str)):
        raise TypeError('st_ruid must be a string or None')
    return (app_id + platform_id + str(timestamp_ms) + body + (udid or '') + (st_ruid or '')).encode('utf-8')
_知乎_fingerprint_protocol_signature_input = signature_input
del signature_input

def registration_headers(body: str, *, app_id: str, platform_id: str, timestamp_ms: int, udid: str | None=None, st_ruid: str | None=None, sign_key: str=_知乎_fingerprint_protocol_DEFAULT_SIGN_KEY) -> dict[str, str]:
    """Build the SDK headers, preserving the encoded body's trailing LF.

    The apparent HmacSHA256 constant is transformed by j.m.d's exception path
    into HmacSHA1 ("HmacSHA" + str(256 >> 8)). The wire digest is 40 hex chars.
    """
    content = _知乎_fingerprint_protocol_signature_input(body, app_id=app_id, platform_id=platform_id, timestamp_ms=timestamp_ms, udid=udid, st_ruid=st_ruid)
    if not isinstance(sign_key, str):
        raise TypeError('sign_key must be a string')
    headers = {'X-APP-ID': app_id, 'X-PLATFORM-ID': platform_id, 'X-REQ-TS': str(timestamp_ms), 'X-REQ-SIGNATURE': _知乎_fingerprint_protocol_hmac.new(sign_key.encode('utf-8'), content, _知乎_fingerprint_protocol_hashlib.sha1).hexdigest()}
    if udid:
        headers['X-UDID'] = udid
    if st_ruid:
        headers['X-ZST-82'] = st_ruid
    for name, value in headers.items():
        if any((character in value for character in '\r\n\x00')):
            raise ValueError(f'invalid line break in {name}')
    return headers
_知乎_fingerprint_protocol_registration_headers = registration_headers
del registration_headers

def prepare_registration(metadata_json: str | bytes, *, app_id: str, platform_id: str, timestamp_ms: int, udid: str | None=None, st_ruid: str | None=None, aes_key: bytes=_知乎_fingerprint_protocol_DEFAULT_AES_KEY, sign_key: str=_知乎_fingerprint_protocol_DEFAULT_SIGN_KEY) -> _知乎_fingerprint_protocol_FingerprintRequest:
    """Prepare raw body and headers; caller follows the real server P policy."""
    body = _知乎_fingerprint_protocol_encode_payload(metadata_json, aes_key=aes_key)
    headers = _知乎_fingerprint_protocol_registration_headers(body, app_id=app_id, platform_id=platform_id, timestamp_ms=timestamp_ms, udid=udid, st_ruid=st_ruid, sign_key=sign_key)
    headers['Content-Type'] = _知乎_fingerprint_protocol_CONTENT_TYPE
    return _知乎_fingerprint_protocol_FingerprintRequest(body=body.encode('ascii'), headers=headers)
_知乎_fingerprint_protocol_prepare_registration = prepare_registration
del prepare_registration

def parse_st_ruid(response: str | bytes) -> str:
    """Read the server's top-level st_ruid; do not locally invent/decrypt it.

    The non-TFraud /d branch stores this value verbatim. A server-selected
    TFraud /s branch has extra SDK-specific response processing outside this
    function; callers must not silently substitute the non-TFraud flow.
    """
    payload = _知乎_fingerprint_protocol_json.loads(response)
    value = payload.get('st_ruid') if isinstance(payload, dict) else None
    if not isinstance(value, str) or not value:
        raise ValueError('response does not contain a nonempty top-level st_ruid')
    return value
_知乎_fingerprint_protocol_parse_st_ruid = parse_st_ruid
del parse_st_ruid

# ===== 知乎协议：guest_bootstrap =====

"""Pure request preparation for the APK's CloudID anonymous bootstrap.

This module performs no I/O. Device properties and session values are never
read from the host, environment, files, Android, or SDKs. Unknown identity
fields stay absent; a random UUID/UDID/MS-ID is not invented. The minimal map
uses only Java Builder numeric defaults and this APK's public application
metadata. It has not been established that the server accepts that minimal
map. Callers must distinguish preparing a request from completing bootstrap.
"""
import math as _知乎_guest_bootstrap_math
import re as _知乎_guest_bootstrap_re
from collections.abc import Callable as _知乎_guest_bootstrap_Callable, Mapping as _知乎_guest_bootstrap_Mapping
from urllib.parse import quote_plus as _知乎_guest_bootstrap_quote_plus
_知乎_guest_bootstrap_PreparedRequest = _知乎_app_protocol_PreparedRequest
_知乎_guest_bootstrap_prepare_request = _知乎_app_protocol_prepare_request
_知乎_guest_bootstrap_APP_VERSION = _知乎_app_profile_APP_VERSION
_知乎_guest_bootstrap_APP_VERSION_CODE = _知乎_app_profile_APP_VERSION_CODE
_知乎_guest_bootstrap_APP_BUNDLE_ID = _知乎_app_profile_APP_BUNDLE_ID
_知乎_guest_bootstrap__default_encrypt = _知乎_bangcle_crypto_encrypt
_知乎_guest_bootstrap__cloudid_sign = _知乎_cloudid_signature_sign
_知乎_guest_bootstrap__BASE = 'https://api.zhihu.com/api/account/prod/init/'
_知乎_guest_bootstrap_ENDPOINTS = {'new_flow_check': _知乎_guest_bootstrap__BASE + 'new_flow_check', 'udid': _知乎_guest_bootstrap__BASE + 'udid', 'udid_guest': _知乎_guest_bootstrap__BASE + 'udid_guest'}
_知乎_guest_bootstrap_SIGN_VERSION = '2'
_知乎_guest_bootstrap__NUMERIC_DEFAULTS = {'tz_of': 0, 'nt_st': 0, 'cp_ct': 0, 'tt_mem': 0, 'fr_mem': 0, 'tt_st': 0, 'fr_st': 0, 'bt_ck': 0, 'latitude': 0.0, 'longitude': 0.0, 'zx_expired': 0, 'app_install_time': 0}

def minimal_device_info() -> dict[str, str | int | float]:
    """Return Java primitive defaults plus known app metadata, not a device ID.

    Real app collection replaces several zero values with runtime data. These
    zeros mean no such data was supplied here; server acceptance is unproven.
    """
    return {**_知乎_guest_bootstrap__NUMERIC_DEFAULTS, 'app_version': _知乎_guest_bootstrap_APP_VERSION, 'app_build': _知乎_guest_bootstrap_APP_VERSION_CODE, 'bundle_id': _知乎_guest_bootstrap_APP_BUNDLE_ID}
_知乎_guest_bootstrap_minimal_device_info = minimal_device_info
del minimal_device_info

def _form_value(value) -> str:
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and _知乎_guest_bootstrap_math.isfinite(value):
        return str(value)
    raise TypeError('DeviceInfo fields must be finite numbers, strings, booleans or None')
_知乎_guest_bootstrap__form_value = _form_value
del _form_value

def build_bootstrap_form(device_info: _知乎_guest_bootstrap_Mapping[str, str | int | float | None] | None=None, *, source: str='com.zhihu.android') -> bytes:
    """Build the sorted form used by all three bootstrap POSTs.

    An explicit mapping replaces the minimal map entirely. Add any known
    optional ExtraParams there. Java TreeMap uses String.compareTo; null and
    empty string values are skipped by FormBody creation, numeric zero is kept.
    """
    if not isinstance(source, str) or not source:
        raise ValueError('source must be a nonempty explicit package name')
    fields = _知乎_guest_bootstrap_minimal_device_info() if device_info is None else dict(device_info)
    fields['source'] = source
    if any((not isinstance(key, str) or not _知乎_guest_bootstrap_re.fullmatch('[A-Za-z0-9_]+', key) for key in fields)):
        raise TypeError('DeviceInfo field names must be ASCII form identifiers')
    pairs = []
    for key in sorted(fields, key=lambda item: item.encode('utf-16-be')):
        value = fields[key]
        if value is None or value == '':
            continue
        text = _知乎_guest_bootstrap__form_value(value)
        pairs.append(_知乎_guest_bootstrap_quote_plus(key, safe='*') + '=' + _知乎_guest_bootstrap_quote_plus(text, safe='*').replace('~', '%7E'))
    return '&'.join(pairs).encode('ascii')
_知乎_guest_bootstrap_build_bootstrap_form = build_bootstrap_form
del build_bootstrap_form

def cloudid_signature(form_body: bytes, *, app_id: str, secure_key: str, timestamp: int | str, udid: str='', backup_udid: str='') -> str:
    """CloudIDHelper.encrypt's confirmed seven-string normal branch.

    JNI args are sign_version, udid, backup_udid, form, app_id, req_ts, key.
    The native HMAC concatenates app_id+version+form+udid+req_ts; backup_udid is
    unused in that branch. Neither HTTP method nor URL belongs in the input.
    """
    if not isinstance(form_body, bytes):
        raise TypeError('form_body must be bytes')
    if not isinstance(app_id, str) or not app_id:
        raise ValueError('app_id must be explicit and nonempty')
    if not isinstance(secure_key, str) or not secure_key:
        raise ValueError('secure_key must be explicit and nonempty')
    if not isinstance(udid, str) or not isinstance(backup_udid, str):
        raise TypeError('udid and backup_udid must be strings')
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, str)):
        raise TypeError('timestamp must be epoch seconds as an integer or string')
    ts = str(timestamp)
    if not ts.isascii() or not ts.isdigit():
        raise ValueError('timestamp must contain only epoch-second digits')
    text = form_body.decode('ascii')
    return _知乎_guest_bootstrap__cloudid_sign(_知乎_guest_bootstrap_SIGN_VERSION, udid, backup_udid, text, app_id, ts, secure_key)
_知乎_guest_bootstrap_cloudid_signature = cloudid_signature
del cloudid_signature

def _set_header(headers: dict[str, str], name: str, value: str | None) -> None:
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value
_知乎_guest_bootstrap__set_header = _set_header
del _set_header

def prepare_bootstrap_request(endpoint: str, device_info: _知乎_guest_bootstrap_Mapping[str, str | int | float | None] | None=None, *, app_id: str, secure_key: str, timestamp: int | str, udid: str='', backup_udid: str='', headers: _知乎_guest_bootstrap_Mapping[str, str] | None=None, encrypt: _知乎_guest_bootstrap_Callable[[bytes], bytes]=_知乎_guest_bootstrap__default_encrypt) -> _知乎_guest_bootstrap_PreparedRequest:
    """Prepare one POST, including CloudID HMAC and common API envelope.

    The caller manages the serial response-dependent new_flow_check / udid /
    udid_guest flow. This helper never sends a request or claims registration
    succeeded. Normal API headers/Authorization must be supplied explicitly.
    """
    if endpoint not in _知乎_guest_bootstrap_ENDPOINTS:
        raise ValueError('endpoint must be new_flow_check, udid or udid_guest')
    body = _知乎_guest_bootstrap_build_bootstrap_form(device_info)
    signature = _知乎_guest_bootstrap_cloudid_signature(body, app_id=app_id, secure_key=secure_key, timestamp=timestamp, udid=udid, backup_udid=backup_udid)
    copied = dict(headers or {})
    for name, value in copied.items():
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError('header names and values must be strings')
        if any((char in name + value for char in '\r\n\x00')):
            raise ValueError('headers must not contain newline or NUL characters')
    _知乎_guest_bootstrap__set_header(copied, 'Content-Type', 'application/x-www-form-urlencoded')
    _知乎_guest_bootstrap__set_header(copied, 'Content-Length', None)
    _知乎_guest_bootstrap__set_header(copied, 'x-app-id', app_id)
    _知乎_guest_bootstrap__set_header(copied, 'x-sign-version', _知乎_guest_bootstrap_SIGN_VERSION)
    _知乎_guest_bootstrap__set_header(copied, 'x-req-ts', str(timestamp))
    _知乎_guest_bootstrap__set_header(copied, 'x-req-signature', signature)
    _知乎_guest_bootstrap__set_header(copied, 'x-udid', udid or backup_udid or None)
    return _知乎_guest_bootstrap_prepare_request(_知乎_guest_bootstrap_ENDPOINTS[endpoint], body, copied, encrypt=encrypt)
_知乎_guest_bootstrap_prepare_bootstrap_request = prepare_bootstrap_request
del prepare_bootstrap_request


def prepare_bootstrap_intercepted_request(
    endpoint: str,
    device_info: _知乎_guest_bootstrap_Mapping[str, str | int | float | None] | None = None,
    *, app_id: str, secure_key: str, timestamp: int | str,
    udid: str = '', backup_udid: str = '',
    headers: _知乎_guest_bootstrap_Mapping[str, str] | None = None,
    encrypt: _知乎_guest_bootstrap_Callable[[bytes], bytes] = _知乎_guest_bootstrap__default_encrypt,
) -> _知乎_guest_bootstrap_PreparedRequest:
    """Prepare one default init request without forcing an extra signature."""
    if endpoint not in _知乎_guest_bootstrap_ENDPOINTS:
        raise ValueError('endpoint must be new_flow_check, udid or udid_guest')
    body = _知乎_guest_bootstrap_build_bootstrap_form(device_info)
    signature = _知乎_guest_bootstrap_cloudid_signature(
        body, app_id=app_id, secure_key=secure_key, timestamp=timestamp,
        udid=udid, backup_udid=backup_udid)
    fields = _知乎_app_protocol__ordered_header_items(headers) if headers is not None else None
    if fields is None:
        fields = tuple((headers or {}).items()) + tuple(getattr(headers, 'extra_header_fields', ()))
    fields = list(fields)
    for name, value in fields:
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError('header names and values must be strings')
        if any(char in name + value for char in '\r\n\x00'):
            raise ValueError('headers must not contain newline or NUL characters')

    def set_header(name, value):
        fields[:] = [(key, item) for key, item in fields if key.lower() != name.lower()]
        if value is not None:
            fields.append((name, value))

    set_header('Content-Type', 'application/x-www-form-urlencoded')
    set_header('Content-Length', None)
    set_header('x-app-id', app_id)
    set_header('x-sign-version', _知乎_guest_bootstrap_SIGN_VERSION)
    set_header('x-req-ts', str(timestamp))
    set_header('x-req-signature', signature)
    set_header('x-udid', udid or backup_udid or None)
    intercepted = _知乎_app_protocol_encrypt_intercepted_request(
        _知乎_guest_bootstrap_ENDPOINTS[endpoint], body, fields, encrypt=encrypt)
    return _知乎_guest_bootstrap_PreparedRequest(
        body=intercepted.body,
        headers=_知乎_api_headers_ApiHeaderMap.from_header_items(intercepted.header_items))
_知乎_guest_bootstrap_prepare_bootstrap_intercepted_request = prepare_bootstrap_intercepted_request
del prepare_bootstrap_intercepted_request
_知乎_guest_bootstrap___all__ = ['ENDPOINTS', 'SIGN_VERSION', 'minimal_device_info', 'build_bootstrap_form', 'cloudid_signature', 'prepare_bootstrap_request']

# ===== 知乎协议：session =====

"""In-memory anonymous bootstrap, using only explicit transport and app constants.

No session file, Cookie database, environment variable, device, hardware SDK or
external process is read. Requests are prepared locally and sent only through
the provided four-argument transport callback. No tokens/cookies are printed,
persisted, included in repr, or added to public diagnostic metadata.
"""
import json as _知乎_session_json
import math as _知乎_session_math
import time as _知乎_session_time
from collections.abc import Callable as _知乎_session_Callable, Mapping as _知乎_session_Mapping
from dataclasses import dataclass as _知乎_session_dataclass, field as _知乎_session_field
_知乎_session_normalize_header_values = _知乎_app_protocol_normalize_header_values
_知乎_session_prepare_request = _知乎_app_protocol_prepare_request
_知乎_session_reference_headers = _知乎_app_profile_reference_headers
_知乎_session_software_build_code = _知乎_app_profile_software_build_code
_知乎_session_raw_timezone_offset_seconds = _知乎_app_profile_raw_timezone_offset_seconds
_知乎_session__encrypt = _知乎_bangcle_crypto_encrypt
_知乎_session_ENDPOINTS = _知乎_guest_bootstrap_ENDPOINTS
_知乎_session_minimal_device_info = _知乎_guest_bootstrap_minimal_device_info
_知乎_session_prepare_bootstrap_request = _知乎_guest_bootstrap_prepare_bootstrap_request

_知乎_session_prepare_bootstrap_intercepted_request = _知乎_guest_bootstrap_prepare_bootstrap_intercepted_request
_知乎_session_APP_CLIENT_ID = '8d5227e0aaaa4797a763ac64e0c3b8'
_知乎_session_CLOUD_APP_ID = '1355'
_知乎_session_CLOUD_SECURE_KEY = 'dd49a835-56e7-4a0f-95b5-efd51ea5397f'
_知乎_session_GUEST_TOKEN_URL = 'https://api.zhihu.com/api/account/prod/guests/token'
_知乎_session__MAX_RESPONSE_BYTES = 1024 * 1024
_知乎_session_Transport = _知乎_session_Callable[[str, bytes, dict[str, str], float], tuple[int, str | bytes]]

class SessionBootstrapError(RuntimeError):
    """A bounded bootstrap stage failed; diagnostics exclude session secrets."""

    def __init__(self, stage, reason, *, http_status=None, error_code=None, business_status=None, message=None, metadata=None):
        self.stage = stage
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code
        self.business_status = business_status
        self.message = message
        self.metadata = dict(metadata or {})
        parts = ['匿名会话初始化失败', stage, reason]
        if http_status is not None:
            parts.append(f'HTTP {http_status}')
        if message:
            parts.append(message)
        super().__init__('；'.join(parts))
_知乎_session_SessionBootstrapError = SessionBootstrapError
del SessionBootstrapError


def _set_header(headers, name, value):
    ordered = _知乎_app_protocol__ordered_header_items(headers)
    if ordered is not None:
        fields = [(key, item) for key, item in ordered if key.lower() != name.lower()]
        if value is not None:
            fields.append((name, value))
        copied = _知乎_api_headers_ApiHeaderMap.from_header_items(fields)
        headers.clear()
        headers.update(copied)
        headers.extra_header_fields = copied.extra_header_fields
        headers.wire_header_items = copied.wire_header_items
        return
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value
_知乎_session__set_header = _set_header
del _set_header

def _header(headers, name):
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None
_知乎_session__header = _header
del _header

def _safe_header(value, *, allow_empty=False):
    return isinstance(value, str) and (allow_empty or bool(value)) and (not any((char in value for char in '\r\n\x00')))
_知乎_session__safe_header = _safe_header
del _safe_header

def _refusal_reason(status, *codes):
    for value in codes:
        if isinstance(value, str) and len(value) <= 12 and value.isascii() and value.isdigit():
            value = int(value)
        if isinstance(value, int) and (not isinstance(value, bool)):
            reason = {401: 'illegal_request', 403: 'access_denied', 429: 'rate_limited', 451: 'access_denied', 50002: 'interface_forbidden', 40362: 'risk_control', 50004: 'login_required'}.get(value)
            if reason:
                return reason
    return {401: 'login_required', 403: 'access_denied', 429: 'rate_limited', 451: 'access_denied'}.get(status)
_知乎_session__refusal_reason = _refusal_reason
del _refusal_reason


def _base_headers(explicit):
    result = _知乎_session_reference_headers()
    result['Authorization'] = 'oauth ' + _知乎_session_APP_CLIENT_ID
    fields = list(result.items())
    if explicit is not None:
        if not isinstance(explicit, _知乎_session_Mapping):
            raise TypeError('headers must be a string mapping')
        incoming = _知乎_app_protocol__ordered_header_items(explicit)
        if incoming is None:
            incoming = tuple(explicit.items()) + tuple(getattr(explicit, 'extra_header_fields', ()))
        for name, value in incoming:
            if not isinstance(name, str) or not _知乎_session__safe_header(value, allow_empty=True) or any(char in name for char in '\r\n\x00:'):
                raise ValueError('headers contain an invalid name or value')
        overridden = {name.lower() for name, value in incoming}
        fields = [(name, value) for name, value in fields if name.lower() not in overridden]
        fields.extend(incoming)
    return _知乎_api_headers_ApiHeaderMap.from_header_items(
        (name, _知乎_app_protocol__normalized_header_value(value)) for name, value in fields)
_知乎_session__base_headers = _base_headers
del _base_headers

def _object(payload):
    if not isinstance(payload, dict):
        return {}
    data = payload.get('data')
    return data if isinstance(data, dict) else payload
_知乎_session__object = _object
del _object

@_知乎_session_dataclass(repr=False)
class AnonymousSession:
    _udid: str = _知乎_session_field(default='', repr=False)
    _access_token: str = _知乎_session_field(default='', repr=False)
    _cookies: dict[str, str] = _知乎_session_field(default_factory=dict, repr=False)
    token_type: str | None = None
    split_udid_guest_api: bool | None = None
    after_privacy_agreed: bool | None = None
    guest_require_msid: bool | None = None
    attempts: list[dict] = _知乎_session_field(default_factory=list)

    @property
    def udid(self):
        return self._udid

    @property
    def access_token(self):
        return self._access_token

    @property
    def ok(self):
        return bool(self._udid and self._access_token)

    def __repr__(self):
        return f'AnonymousSession(ok={self.ok}, stages={len(self.attempts)})'

    def metadata(self):
        return {'ok': self.ok, 'split_udid_guest_api': self.split_udid_guest_api, 'after_privacy_agreed': self.after_privacy_agreed, 'guest_require_msid': self.guest_require_msid, 'attempts': [dict(attempt) for attempt in self.attempts]}

    def headers(self):
        """Return a fresh credential mapping deliberately, never via repr/logs.

        PassportConfigs uses literal Bearer, irrespective of token_type.
        Cookie's confirmed server fields are q_c0/z_c0; no d_c0 is synthesized.
        """
        result = {}
        if self._access_token:
            result['Authorization'] = 'Bearer ' + self._access_token
        if self._udid:
            result['x-udid'] = self._udid
        if self._cookies:
            result['Cookie'] = '; '.join((name + '=' + self._cookies[name] for name in ('q_c0', 'z_c0') if name in self._cookies))
        return result

    def _fail(self, stage, reason, **kwargs):
        message = kwargs.get('message')
        if isinstance(message, str):
            for secret in (self._udid, self._access_token, *self._cookies.values()):
                if secret:
                    message = message.replace(secret, '[redacted]')
            kwargs['message'] = message[:500]
        raise _知乎_session_SessionBootstrapError(stage, reason, metadata=self.metadata(), **kwargs)

    def _request(self, stage, url, prepared, transport, timeout):
        try:
            outgoing = (prepared.headers.copy() if isinstance(prepared.headers, _知乎_api_headers_ApiHeaderMap)
                        else dict(prepared.headers))
            raw = transport(url, prepared.body, outgoing, timeout)
        except Exception as exc:
            self.attempts.append({'stage': stage, 'ok': False, 'reason': 'network_error'})
            self._fail(stage, 'network_error', message=type(exc).__name__)
        if not isinstance(raw, tuple) or len(raw) != 2:
            self._fail(stage, 'invalid_transport_response')
        status, body = raw
        if isinstance(status, bool) or not isinstance(status, int) or (not isinstance(body, (str, bytes))):
            self._fail(stage, 'invalid_transport_response')
        if isinstance(body, bytes):
            if len(body) > _知乎_session__MAX_RESPONSE_BYTES:
                self._fail(stage, 'response_too_large', http_status=status)
            text = body.decode('utf-8', 'replace')
        else:
            if len(body.encode('utf-8')) > _知乎_session__MAX_RESPONSE_BYTES:
                self._fail(stage, 'response_too_large', http_status=status)
            text = body
        try:
            payload = _知乎_session_json.loads(text)
        except (ValueError, TypeError):
            payload = None
        obj = payload if isinstance(payload, dict) else {}
        error = obj.get('error')
        error = error if isinstance(error, dict) else {}
        code = obj.get('code')
        if code is None:
            code = error.get('code')
        business = obj.get('status_code', obj.get('statusCode'))
        message = obj.get('message') or error.get('message')
        diagnostic = {'stage': stage, 'http_status': status, 'error_code': code if isinstance(code, (int, str)) else None, 'business_status': business if isinstance(business, (int, str)) else None}
        refusal = _知乎_session__refusal_reason(status, code, error.get('code'), business)
        failed = refusal is not None or status != 200 or payload is None or (not isinstance(payload, dict)) or bool(error) or (business not in (None, 0, 200, '0', '200'))
        diagnostic['ok'] = not failed
        self.attempts.append(diagnostic)
        if failed:
            reason = refusal or ('network_error' if status < 0 else 'redirect_not_allowed' if 300 <= status < 400 else 'http_error' if status != 200 else 'bad_json' if payload is None else 'server_error')
            self._fail(stage, reason, http_status=status, error_code=diagnostic['error_code'], business_status=diagnostic['business_status'], message=message if isinstance(message, str) else None)
        return payload

    def _collect_udid(self, payload):
        obj = _知乎_session__object(payload)
        udid = obj.get('udid') or obj.get('device_id')
        if udid is not None:
            if not _知乎_session__safe_header(udid):
                self._fail('session_fields', 'invalid_udid')
            self._udid = udid
        msid_flag = obj.get('guest_require_msid')
        if isinstance(msid_flag, bool):
            self.guest_require_msid = msid_flag

    def _collect_guest(self, payload, *, direct=False):
        obj = _知乎_session__object(payload)
        guest = obj if direct else obj.get('guest')
        if not isinstance(guest, dict):
            return
        access_token = guest.get('access_token')
        if not access_token:
            return
        if not _知乎_session__safe_header(access_token):
            self._fail('session_fields', 'invalid_access_token')
        self._access_token = access_token
        token_type = guest.get('token_type')
        self.token_type = token_type if isinstance(token_type, str) else None
        cookies = guest.get('cookie')
        if isinstance(cookies, dict):
            for name in ('q_c0', 'z_c0'):
                value = cookies.get(name)
                if value:
                    if not _知乎_session__safe_header(value) or ';' in value:
                        self._fail('session_fields', 'invalid_cookie')
                    self._cookies[name] = value

    @classmethod
    def bootstrap(cls, transport: _知乎_session_Transport, *, headers: _知乎_session_Mapping[str, str] | None=None, device_info: _知乎_session_Mapping[str, str | int | float | None] | None=None, timeout: float=15, clock: _知乎_session_Callable[[], float] | None=None):
        """Acquire a fresh anonymous session in memory through bounded stages.

        after_privacy_agreed is retained as server metadata; this function does
        not fabricate privacy consent or any MS-ID/UDID/device identifier. If
        the split flow explicitly requires MS-ID and none was supplied in
        headers, initialization stops with msid_required.
        """
        if not callable(transport):
            raise TypeError('transport must be callable')
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (not _知乎_session_math.isfinite(timeout)) or (timeout <= 0) or (timeout > 300):
            raise ValueError('timeout must be a finite number between 0 and 300 seconds')
        if clock is not None and (not callable(clock)):
            raise TypeError('clock must be callable or None')
        session = cls()
        base = _知乎_session__base_headers(headers)
        bootstrap_info = device_info
        if bootstrap_info is None:
            bootstrap_info = _知乎_session_minimal_device_info()
            bootstrap_info['tz_of'] = _知乎_session_raw_timezone_offset_seconds()
            bootstrap_info['app_build'] = _知乎_session_software_build_code(base)
            for field_name, header_name in (('app_version', 'x-app-version'), ('bundle_id', 'x-app-bundleid')):
                value = _知乎_session__header(base, header_name)
                if value is not None:
                    bootstrap_info[field_name] = value
        current_time = clock if clock is not None else _知乎_session_time.time

        def cloud_request(stage):
            request_headers = base.copy()
            for name, value in session.headers().items():
                _知乎_session__set_header(request_headers, name, value)
            prepared = _知乎_session_prepare_bootstrap_intercepted_request(stage, bootstrap_info, app_id=_知乎_session_CLOUD_APP_ID, secure_key=_知乎_session_CLOUD_SECURE_KEY, timestamp=int(current_time()), udid=session._udid, headers=request_headers)
            return session._request(stage, _知乎_session_ENDPOINTS[stage], prepared, transport, float(timeout))
        try:
            checked = _知乎_session__object(cloud_request('new_flow_check'))
        except _知乎_session_SessionBootstrapError as exc:
            if exc.reason not in ('http_error', 'server_error', 'bad_json'):
                raise
            checked = {}
        for name in ('split_udid_guest_api', 'after_privacy_agreed', 'guest_require_msid'):
            value = checked.get(name)
            if isinstance(value, bool):
                setattr(session, name, value)
        if session.split_udid_guest_api:
            initialized = cloud_request('udid')
        else:
            initialized = cloud_request('udid_guest')
        session._collect_udid(initialized)
        session._collect_guest(initialized)
        if not session._udid:
            session._fail('session_fields', 'missing_udid')
        if not session._access_token:
            if session.guest_require_msid and (not _知乎_session__header(base, 'X-MS-ID')):
                session._fail('guest_token', 'msid_required')
            request_headers = base.copy()
            _知乎_session__set_header(request_headers, 'Content-Type', 'application/x-www-form-urlencoded')
            _知乎_session__set_header(request_headers, 'Content-Length', None)
            _知乎_session__set_header(request_headers, 'x-udid', session._udid)
            intercepted = _知乎_app_protocol_encrypt_intercepted_request(
                _知乎_session_GUEST_TOKEN_URL, b'source=com.zhihu.android',
                request_headers, encrypt=_知乎_session__encrypt)
            prepared = _知乎_app_protocol_PreparedRequest(
                body=intercepted.body,
                headers=_知乎_api_headers_ApiHeaderMap.from_header_items(intercepted.header_items))
            guest = session._request('guest_token', _知乎_session_GUEST_TOKEN_URL, prepared, transport, float(timeout))
            session._collect_guest(guest, direct=True)
        if not session._access_token:
            session._fail('session_fields', 'missing_access_token')
        return session
_知乎_session_AnonymousSession = AnonymousSession
del AnonymousSession
_知乎_session___all__ = ['AnonymousSession', 'SessionBootstrapError']

# ===== 知乎协议：fingerprint =====

"""In-memory fingerprint bootstrap for the recovered public Android protocol.

The service's configuration chooses the /s or /d branch. Only public App
metadata, the current raw timezone offset, and the SDK's own UUIDv4 rule are
used; no Android hardware or privacy/consent values are invented or collected.
Opaque responses stay in memory and are deliberately absent from diagnostics.
The collector follows the Android-provider-unavailable branch: True uses the
SDK UUID, while False omits guid. Android hardware collection is not emulated.
"""
import json as _知乎_fingerprint_json
import math as _知乎_fingerprint_math
import re as _知乎_fingerprint_re
import threading as _知乎_fingerprint_threading
import time as _知乎_fingerprint_time
import uuid as _知乎_fingerprint_uuid
from collections.abc import Callable as _知乎_fingerprint_Callable, Mapping as _知乎_fingerprint_Mapping
from dataclasses import dataclass as _知乎_fingerprint_dataclass, field as _知乎_fingerprint_field
_知乎_fingerprint_normalize_header_values = _知乎_app_protocol_normalize_header_values
_知乎_fingerprint_sign_wire_request = _知乎_app_protocol_sign_wire_request
_知乎_fingerprint_APP_ID = _知乎_app_profile_APP_ID
_知乎_fingerprint_APP_VERSION = _知乎_app_profile_APP_VERSION
_知乎_fingerprint_APP_VERSION_CODE = _知乎_app_profile_APP_VERSION_CODE
_知乎_fingerprint_API_VERSION = _知乎_app_profile_API_VERSION
_知乎_fingerprint_PLATFORM_ID = _知乎_app_profile_PLATFORM_ID
_知乎_fingerprint_software_build_code = _知乎_app_profile_software_build_code
_知乎_fingerprint_raw_timezone_offset_seconds = _知乎_app_profile_raw_timezone_offset_seconds
_知乎_fingerprint__encrypt = _知乎_bangcle_crypto_encrypt
_知乎_fingerprint_decrypt_fingerprint_config = _知乎_bangcle_decrypt_decrypt_fingerprint_config
_知乎_fingerprint_prepare_registration = _知乎_fingerprint_protocol_prepare_registration
_知乎_fingerprint__CONFIG_URL = 'https://api.zhihu.com/zst/events/p'
_知乎_fingerprint__REGISTER_URLS = {True: 'https://api.zhihu.com/zst/events/s', False: 'https://api.zhihu.com/zst/events/d'}
_知乎_fingerprint__MAX_RESPONSE_BYTES = 1024 * 1024
_知乎_fingerprint__MAX_OPAQUE_CHARACTERS = 16384
_知乎_fingerprint__MAX_ATTEMPTS = 64
_知乎_fingerprint__UPDATE_ACTIONS = frozenset({'ZST_AROUSE'})
_知乎_fingerprint_Transport = _知乎_fingerprint_Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]

class FingerprintBootstrapError(RuntimeError):
    """A bounded stage failed; diagnostics contain no opaque session values."""

    def __init__(self, stage, reason, *, http_status=None, error_code=None, business_status=None, metadata=None):
        self.stage = stage
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code
        self.business_status = business_status
        self.metadata = dict(metadata or {})
        parts = ['指纹会话初始化失败', stage, reason]
        if http_status is not None:
            parts.append(f'HTTP {http_status}')
        if error_code is not None:
            parts.append(f'code {error_code}')
        super().__init__('；'.join(parts))
_知乎_fingerprint_FingerprintBootstrapError = FingerprintBootstrapError
del FingerprintBootstrapError

def _header(headers, name):
    result = None
    for key, value in headers.items():
        if key.lower() == name.lower():
            result = value
    return result
_知乎_fingerprint__header = _header
del _header

def _set_header(headers, name, value):
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value
_知乎_fingerprint__set_header = _set_header
del _set_header

def _safe_value(value, *, allow_empty=False):
    return isinstance(value, str) and (allow_empty or bool(value)) and (not any((char in value for char in '\r\n\x00')))
_知乎_fingerprint__safe_value = _safe_value
del _safe_value

def _opaque_header(value):
    return _知乎_fingerprint__safe_value(value) and len(value) <= _知乎_fingerprint__MAX_OPAQUE_CHARACTERS
_知乎_fingerprint__opaque_header = _opaque_header
del _opaque_header

def _base_headers(headers):
    if not isinstance(headers, _知乎_fingerprint_Mapping):
        raise TypeError('headers must be an explicit string mapping')
    result = {'x-app-version': _知乎_fingerprint_APP_VERSION, 'x-api-version': _知乎_fingerprint_API_VERSION}
    for name, value in headers.items():
        if not isinstance(name, str) or not name or any((char in name for char in '\r\n\x00:')) or (not _知乎_fingerprint__safe_value(value, allow_empty=True)):
            raise ValueError('headers contain an invalid name or value')
        _知乎_fingerprint__set_header(result, name, value)
    result = _知乎_fingerprint_normalize_header_values(result)
    if not _知乎_fingerprint__header(result, 'Authorization') or not _知乎_fingerprint__header(result, 'x-udid'):
        raise ValueError('fingerprint bootstrap requires anonymous Authorization and x-udid headers')
    for name in ('X-ZST-81', 'X-ZST-82', 'X-APP-ID', 'X-PLATFORM-ID', 'X-REQ-TS', 'X-REQ-SIGNATURE', 'Content-Type', 'Content-Length'):
        _知乎_fingerprint__set_header(result, name, None)
    return result
_知乎_fingerprint__base_headers = _base_headers
del _base_headers

def _metadata_app_build(headers):
    """Use an explicit numeric VersionCode, otherwise the known package build.

    x-app-build is a build type such as 'release', not the numeric SDK build.
    No mapping is inferred from an arbitrary x-app-version string.
    """
    return _知乎_fingerprint_software_build_code(headers)
_知乎_fingerprint__metadata_app_build = _metadata_app_build
del _metadata_app_build

def _safe_code(value):
    if isinstance(value, int) and (not isinstance(value, bool)):
        return value if abs(value) < 10 ** 12 else None
    if isinstance(value, str) and _知乎_fingerprint_re.fullmatch('-?[0-9]{1,12}', value):
        return value
    return None
_知乎_fingerprint__safe_code = _safe_code
del _safe_code

def _refusal_reason(status, *codes):
    for value in codes:
        if isinstance(value, str) and len(value) <= 12 and value.isascii() and value.isdigit():
            value = int(value)
        if isinstance(value, int) and (not isinstance(value, bool)):
            reason = {401: 'illegal_request', 403: 'access_denied', 429: 'rate_limited', 451: 'access_denied', 50002: 'interface_forbidden', 40362: 'risk_control', 50004: 'login_required'}.get(value)
            if reason:
                return reason
    return {401: 'login_required', 403: 'access_denied', 429: 'rate_limited', 451: 'access_denied'}.get(status)
_知乎_fingerprint__refusal_reason = _refusal_reason
del _refusal_reason

def _response_object(raw):
    try:
        payload = _知乎_fingerprint_json.loads(raw)
    except (ValueError, TypeError, UnicodeError):
        return None
    return payload if isinstance(payload, dict) else None
_知乎_fingerprint__response_object = _response_object
del _response_object

@_知乎_fingerprint_dataclass(repr=False)
class FingerprintSession:
    _tfraud_enabled: bool | None = _知乎_fingerprint_field(default=None, repr=False)
    _ruid: str = _知乎_fingerprint_field(default='', repr=False)
    _sdk_data: str = _知乎_fingerprint_field(default='', repr=False)
    _anonymous_guid: str = _知乎_fingerprint_field(default='', repr=False)
    _attempts: list[dict] = _知乎_fingerprint_field(default_factory=list, repr=False)
    _update_lock: object = _知乎_fingerprint_field(default_factory=_知乎_fingerprint_threading.Lock, repr=False)
    _state_lock: object = _知乎_fingerprint_field(default_factory=_知乎_fingerprint_threading.RLock, repr=False)
    _timezone_offset_seconds: int = _知乎_fingerprint_field(default_factory=_知乎_fingerprint_raw_timezone_offset_seconds, repr=False)

    @property
    def tfraud_enabled(self):
        return self._tfraud_enabled

    @property
    def ok(self):
        return bool(self._ruid and (not self._tfraud_enabled or self._sdk_data))

    def __repr__(self):
        return f'FingerprintSession(ok={self.ok}, tfraud_enabled={self._tfraud_enabled}, stages={len(self._attempts)})'

    def metadata(self):
        with self._state_lock:
            return {'ok': self.ok, 'tfraud_enabled': self._tfraud_enabled, 'attempts': [dict(attempt) for attempt in self._attempts]}

    def headers(self):
        """Deliberately expose a fresh header mapping only to the caller."""
        with self._state_lock:
            result = {}
            if self._ruid:
                result['X-ZST-82'] = self._ruid
            if self._tfraud_enabled and self._sdk_data:
                result['X-ZST-81'] = self._sdk_data
            return result

    def _record_attempt(self, diagnostic):
        with self._state_lock:
            self._attempts.append(diagnostic)
            del self._attempts[:-_知乎_fingerprint__MAX_ATTEMPTS]

    def _fail(self, stage, reason, *, http_status=None, error_code=None, business_status=None):
        if self._attempts and self._attempts[-1]['stage'] == stage:
            diagnostic = self._attempts[-1]
        else:
            diagnostic = {'stage': stage}
            self._record_attempt(diagnostic)
        diagnostic.update(ok=False, reason=reason)
        if http_status is None:
            http_status = diagnostic.get('http_status')
        else:
            diagnostic['http_status'] = http_status
        if error_code is not None:
            diagnostic['error_code'] = _知乎_fingerprint__safe_code(error_code)
        if business_status is not None:
            diagnostic['business_status'] = _知乎_fingerprint__safe_code(business_status)
        raise _知乎_fingerprint_FingerprintBootstrapError(stage, reason, http_status=http_status, error_code=_知乎_fingerprint__safe_code(error_code), business_status=_知乎_fingerprint__safe_code(business_status), metadata=self.metadata()) from None

    def _request(self, stage, url, body, headers, transport, timeout):
        failed = False
        try:
            response = transport(url, body, dict(headers), timeout)
        except Exception:
            failed = True
        if failed:
            self._fail(stage, 'network_error')
        if not isinstance(response, tuple) or len(response) != 2:
            self._fail(stage, 'invalid_transport_response')
        status, raw = response
        if isinstance(status, bool) or not isinstance(status, int) or (not isinstance(raw, (str, bytes))):
            self._fail(stage, 'invalid_transport_response')
        raw = raw.encode('utf-8') if isinstance(raw, str) else raw
        if len(raw) > _知乎_fingerprint__MAX_RESPONSE_BYTES:
            self._fail(stage, 'response_too_large', http_status=status)
        payload = _知乎_fingerprint__response_object(raw)
        error = payload.get('error') if payload else None
        error = error if isinstance(error, dict) else {}
        code = payload.get('code') if payload else None
        if code is None:
            code = error.get('code')
        business = payload.get('status_code', payload.get('statusCode')) if payload else None
        diagnostic = {'stage': stage, 'http_status': status, 'ok': status == 200}
        self._record_attempt(diagnostic)
        refusal = _知乎_fingerprint__refusal_reason(status, code, error.get('code'), business)
        if refusal is not None or status != 200 or error or (business not in (None, 0, 200, '0', '200')):
            reason = refusal or ('network_error' if status < 0 else 'redirect_not_allowed' if 300 <= status < 400 else 'http_error' if status != 200 else 'server_error')
            self._fail(stage, reason, http_status=status, error_code=code, business_status=business)
        return (raw, payload)

    def _decode(self, stage, raw, decoder):
        failed = False
        try:
            clear = decoder(raw)
        except Exception:
            failed = True
        if failed or not isinstance(clear, str) or len(clear) > _知乎_fingerprint__MAX_RESPONSE_BYTES:
            self._fail(stage, 'invalid_encrypted_response')
        return clear

    @classmethod
    def bootstrap(cls, transport: _知乎_fingerprint_Transport, *, headers: _知乎_fingerprint_Mapping[str, str], timeout: float=15, decoder: _知乎_fingerprint_Callable[[bytes], str] | None=None, clock: _知乎_fingerprint_Callable[[], float] | None=None, timezone_offset_seconds: int | None=None):
        """Acquire fresh SDK headers in two bounded, explicit requests.

        ``transport(url, data, headers, timeout)`` must use GET when data is
        None and POST when data is bytes, and must not follow redirects. The
        ordinary App signature is calculated over the original SDK wire body;
        that body must not be encrypted again by the common request envelope.
        Config/decryption failures stop rather than silently changing True to
        False. Decoder/clock injection exists for deterministic offline tests.
        """
        if not callable(transport):
            raise TypeError('transport must be callable')
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (not _知乎_fingerprint_math.isfinite(timeout)) or (not 0 < timeout <= 300):
            raise ValueError('timeout must be a finite number between 0 and 300 seconds')
        if decoder is not None and (not callable(decoder)):
            raise TypeError('decoder must be callable or None')
        if clock is not None and (not callable(clock)):
            raise TypeError('clock must be callable or None')
        base = _知乎_fingerprint__base_headers(headers)
        decode = decoder if decoder is not None else _知乎_fingerprint_decrypt_fingerprint_config
        current_time = clock if clock is not None else _知乎_fingerprint_time.time
        timezone_offset = (_知乎_fingerprint_raw_timezone_offset_seconds()
                           if timezone_offset_seconds is None else timezone_offset_seconds)
        timezone_offset = _知乎_app_profile_validate_timezone_offset_seconds(timezone_offset)
        session = cls(_timezone_offset_seconds=timezone_offset)
        config = _知乎_fingerprint_sign_wire_request(_知乎_fingerprint__CONFIG_URL, b'', base, encrypt=_知乎_fingerprint__encrypt)
        raw, _ = session._request('fingerprint_config', _知乎_fingerprint__CONFIG_URL, None, config.headers, transport, float(timeout))
        policy = session._decode('fingerprint_config', raw, decode).split('|', 1)[0]
        if policy not in ('True', 'False'):
            session._fail('fingerprint_config', 'invalid_policy')
        session._tfraud_enabled = policy == 'True'
        if session._tfraud_enabled:
            session._anonymous_guid = _知乎_fingerprint_uuid.uuid4().hex
        session._register('ZST_LAUNCH', transport, base=base, timeout=float(timeout), decoder=decode, clock=current_time, stage='fingerprint_register')
        return session

    @staticmethod
    def validate_update_action(action):
        """Accept only the explicitly recovered lifecycle event.

        This validates an event selected by the caller; it does not emulate
        Android foreground, privacy or remote-configuration gates.
        """
        if not isinstance(action, str) or action not in _知乎_fingerprint__UPDATE_ACTIONS:
            raise ValueError('action must be the explicit recovered event ZST_AROUSE')
        return action

    def update(self, action, transport: _知乎_fingerprint_Transport, *, headers: _知乎_fingerprint_Mapping[str, str], timeout: float=15, clock: _知乎_fingerprint_Callable[[], float] | None=None):
        """Send one explicit event while retaining this session's identity.

        Reuse the policy, SDK UUID, previous ru and this object's server-sd
        cache. No timer, retry, new guest identity or automatic fallback runs.
        The low-level caller must keep Authorization/UDID in ``headers`` tied
        to the same guest identity; ZhihuClient supplies its own session.
        A refused/malformed response leaves current ru/sd unchanged. Another
        in-flight update fails immediately instead of queuing another event.
        """
        self.validate_update_action(action)
        if not callable(transport):
            raise TypeError('transport must be callable')
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (not _知乎_fingerprint_math.isfinite(timeout)) or (not 0 < timeout <= 300):
            raise ValueError('timeout must be a finite number between 0 and 300 seconds')
        if clock is not None and (not callable(clock)):
            raise TypeError('clock must be callable or None')
        base = _知乎_fingerprint__base_headers(headers)
        if not self.ok or not isinstance(self._tfraud_enabled, bool):
            raise _知乎_fingerprint_FingerprintBootstrapError('fingerprint_update', 'not_initialized')
        if not self._update_lock.acquire(blocking=False):
            raise _知乎_fingerprint_FingerprintBootstrapError('fingerprint_update', 'update_in_progress')
        try:
            self._register(action, transport, base=base, timeout=float(timeout), decoder=_知乎_fingerprint_decrypt_fingerprint_config, clock=clock if clock is not None else _知乎_fingerprint_time.time, stage='fingerprint_update')
            return self.metadata()
        finally:
            self._update_lock.release()

    def _register(self, action, transport, *, base, timeout, decoder, clock, stage):
        with self._state_lock:
            policy, guid = (self._tfraud_enabled, self._anonymous_guid)
            previous_ru, cached_sd = (self._ruid, self._sdk_data)
        metadata = {}
        if policy:
            metadata['guid'] = guid
        metadata.update({'app_id': _知乎_fingerprint_APP_ID, 'app_version': _知乎_fingerprint__header(base, 'x-app-version'), 'app_build': _知乎_fingerprint__metadata_app_build(base), 'api_version': _知乎_fingerprint__header(base, 'x-api-version'), 'platform_id': _知乎_fingerprint_PLATFORM_ID, 'action': action, 'timezone': str(self._timezone_offset_seconds), 'icid': '0'})
        invalid_clock = False
        try:
            now = clock()
            invalid_clock = isinstance(now, bool) or not isinstance(now, (int, float)) or (not _知乎_fingerprint_math.isfinite(now)) or (now < 0)
        except Exception:
            invalid_clock = True
        if invalid_clock:
            self._fail(stage, 'invalid_clock')
        prepared = _知乎_fingerprint_prepare_registration(_知乎_fingerprint_json.dumps(metadata, ensure_ascii=False, separators=(',', ':')), app_id=_知乎_fingerprint_APP_ID, platform_id=_知乎_fingerprint_PLATFORM_ID, timestamp_ms=int(now * 1000), udid=_知乎_fingerprint__header(base, 'x-udid'), st_ruid=previous_ru)
        request_headers = dict(base)
        if policy and cached_sd:
            _知乎_fingerprint__set_header(request_headers, 'X-ZST-81', cached_sd)
        for name, value in prepared.headers.items():
            _知乎_fingerprint__set_header(request_headers, name, value)
        url = _知乎_fingerprint__REGISTER_URLS[policy]
        request = _知乎_fingerprint_sign_wire_request(url, prepared.body, request_headers, encrypt=_知乎_fingerprint__encrypt)
        raw, payload = self._request(stage, url, request.body, request.headers, transport, timeout)
        if payload is None:
            self._fail(stage, 'bad_json')
        st_ruid = payload.get('st_ruid')
        if not isinstance(st_ruid, str) or not st_ruid or len(st_ruid) > _知乎_fingerprint__MAX_OPAQUE_CHARACTERS:
            self._fail(stage, 'missing_or_invalid_st_ruid')
        if policy:
            parts = self._decode(stage, st_ruid.encode('utf-8'), decoder).split('|')
            if len(parts) != 2 or not all((_知乎_fingerprint__opaque_header(value) for value in parts)):
                self._fail(stage, 'invalid_tfraud_response')
            next_ru, next_sd = parts
        else:
            if not _知乎_fingerprint__opaque_header(st_ruid):
                self._fail(stage, 'missing_or_invalid_st_ruid')
            next_ru, next_sd = (st_ruid, '')
        with self._state_lock:
            self._ruid, self._sdk_data = (next_ru, next_sd)
_知乎_fingerprint_FingerprintSession = FingerprintSession
del FingerprintSession
_知乎_fingerprint___all__ = ['FingerprintSession', 'FingerprintBootstrapError']

# ===== 知乎协议：parser =====

"""知乎 App 分享链接解析核心（仅标准库，不联网）。

设计约定
--------
1. 所有链接形态的识别规则集中在本文件，知乎改版时优先只改这里的常量/路由表。
2. 只做“识别 + 规范化”，不做网络跳转；短链不猜测资源 ID。
3. 不抛异常给“无法识别”的输入，统一返回 status="unmatched" 的结构化结果。
4. 资源 ID 一律按数字串宽松匹配；people 主页 slug 允许字母、数字、连字符和百分号编码。

已知假设（无法逐条对照官方文档的部分）
--------------------------------------
- App 深链使用复数资源段：answers / questions / articles / pins / collections；
  同时兼容单数写法（answer / question / article / pin / collection）。
- zvideo 深链假设为 zhihu://zvideo/<id>；pin 深链假设为 zhihu://pins/<id>。
- 回答网页链接允许 /answer/<aid> 这种不带 question id 的形态，此时 canonical
  保留为 https://www.zhihu.com/answer/<aid>，并在 notes 中说明。
- 短链域名按 oia.zhihu.com、link.zhihu.com 处理；短链路径不解析 ID。
- 知识付费/故事分享链接 `/km_paid_content/share` 的 `mst` 是服务端分享票据，
  不是可离线还原的编码；只有链接里明文带 book/chapter/section id 时才填入 ids。
"""
import re as _知乎_parser_re
from dataclasses import asdict as _知乎_parser_asdict, dataclass as _知乎_parser_dataclass, field as _知乎_parser_field
from urllib.parse import parse_qs as _知乎_parser_parse_qs, parse_qsl as _知乎_parser_parse_qsl, quote as _知乎_parser_quote, unquote as _知乎_parser_unquote, urlsplit as _知乎_parser_urlsplit
_知乎_parser__URL_RE = _知乎_parser_re.compile("(?:https?://|zhihu://|zhvip://)[A-Za-z0-9\\-._~:/?#\\[\\]@!$&'()*+,;=%]*", _知乎_parser_re.IGNORECASE)
_知乎_parser__ENCODED_URL_RE = _知乎_parser_re.compile("(?:https?|zhihu|zhvip)%3A%2F%2F[A-Za-z0-9\\-._~:/?#\\[\\]@!$&'()*+,;=%]*", _知乎_parser_re.IGNORECASE)
_知乎_parser__TRAILING_PUNCT = set('。，、；：！？）】》」』”’,.;:!?)]}>"\'…')
_知乎_parser__ZHIHU_HOSTS = frozenset({'zhihu.com', 'www.zhihu.com', 'm.zhihu.com', 'zhuanlan.zhihu.com', 'oia.zhihu.com', 'soia.zhihu.com', 'story.zhihu.com', 'link.zhihu.com'})
_知乎_parser__PAID_SHARE_HOSTS = frozenset({'soia.zhihu.com', 'oia.zhihu.com', 'story.zhihu.com'})
_知乎_parser__PAID_SHARE_PATH = '/km_paid_content/share'
_知乎_parser__PAID_ID_KEYS = {'bookid': 'book_id', 'book': 'book_id', 'wellid': 'book_id', 'businessid': 'book_id', 'chapterid': 'chapter_id', 'chapter': 'chapter_id', 'sectionid': 'section_id', 'section': 'section_id'}
_知乎_parser__SHORT_LINK_HOSTS = frozenset({'oia.zhihu.com', 'link.zhihu.com'})
_知乎_parser__DIGITS_RE = _知乎_parser_re.compile('\\d+')
_知乎_parser__RESOURCE_RULES = {'question': {'canonical': 'https://www.zhihu.com/question/{question_id}', 'deeplink': 'zhihu://questions/{question_id}', 'id_key': 'question_id'}, 'answer': {'canonical': 'https://www.zhihu.com/question/{question_id}/answer/{answer_id}', 'deeplink': 'zhihu://answers/{answer_id}', 'id_key': 'answer_id'}, 'article': {'canonical': 'https://zhuanlan.zhihu.com/p/{article_id}', 'deeplink': 'zhihu://articles/{article_id}', 'id_key': 'article_id'}, 'zvideo': {'canonical': 'https://www.zhihu.com/zvideo/{zvideo_id}', 'deeplink': 'zhihu://zvideo/{zvideo_id}', 'id_key': 'zvideo_id'}, 'pin': {'canonical': 'https://www.zhihu.com/pin/{pin_id}', 'deeplink': 'zhihu://pins/{pin_id}', 'id_key': 'pin_id'}, 'people': {'canonical': 'https://www.zhihu.com/people/{people_slug}', 'deeplink': 'zhihu://people/{people_slug}', 'id_key': 'people_slug'}, 'collection': {'canonical': 'https://www.zhihu.com/collection/{collection_id}', 'deeplink': 'zhihu://collections/{collection_id}', 'id_key': 'collection_id'}}
_知乎_parser__WEB_TWO_SEGMENT_RULES = {'question': ('question', 'question_id'), 'answer': ('answer', 'answer_id'), 'p': ('article', 'article_id'), 'article': ('article', 'article_id'), 'zvideo': ('zvideo', 'zvideo_id'), 'pin': ('pin', 'pin_id'), 'collection': ('collection', 'collection_id')}
_知乎_parser__DEEPLINK_SEGMENT_RULES = {'questions': 'question', 'question': 'question', 'answers': 'answer', 'answer': 'answer', 'articles': 'article', 'article': 'article', 'zvideos': 'zvideo', 'zvideo': 'zvideo', 'pins': 'pin', 'pin': 'pin', 'people': 'people', 'collections': 'collection', 'collection': 'collection'}

@_知乎_parser_dataclass
class LinkMatch:
    """单条链接的解析结果。status 为 matched / unmatched。"""
    status: str
    source_form: str
    link_form: str
    resource_type: str | None = None
    resource_id: str | None = None
    ids: dict[str, str] = _知乎_parser_field(default_factory=dict)
    params: dict[str, str] = _知乎_parser_field(default_factory=dict)
    canonical_url: str | None = None
    deeplink: str | None = None
    raw_url: str = ''
    url: str = ''
    share_code: str | None = None
    utm_params: dict[str, str] = _知乎_parser_field(default_factory=dict)
    matched_text: str = ''
    reason: str | None = None
    notes: list[str] = _知乎_parser_field(default_factory=list)

    @property
    def matched(self) -> bool:
        return self.status == 'matched'

    def to_dict(self) -> dict:
        data = _知乎_parser_asdict(self)
        data['matched'] = self.matched
        return data
_知乎_parser_LinkMatch = LinkMatch
del LinkMatch

@_知乎_parser_dataclass
class ParseResult:
    input_text: str
    matches: list[_知乎_parser_LinkMatch]

    @property
    def status(self) -> str:
        return 'matched' if any((m.matched for m in self.matches)) else 'unmatched'

    def to_dict(self) -> dict:
        return {'input': self.input_text, 'status': self.status, 'count': len(self.matches), 'matches': [m.to_dict() for m in self.matches]}
_知乎_parser_ParseResult = ParseResult
del ParseResult

def parse(text: str) -> _知乎_parser_ParseResult:
    """解析一段分享文字或单个链接，返回列表结果（多链接时逐条返回）。"""
    original = '' if text is None else str(text)
    if not original.strip():
        return _知乎_parser_ParseResult(original, [_知乎_parser__unmatched('', '输入为空')])
    found: list[dict] = []
    plain_spans: list[tuple[int, int]] = []
    for match in _知乎_parser__URL_RE.finditer(original):
        raw = _知乎_parser__trim_url(match.group(0))
        if not raw:
            continue
        plain_spans.append(match.span())
        found.append({'snippet': raw, 'url': raw, 'note': None})
    for match in _知乎_parser__ENCODED_URL_RE.finditer(original):
        if _知乎_parser__overlaps(match.span(), plain_spans):
            continue
        decoded = _知乎_parser__trim_url(_知乎_parser_unquote(match.group(0)))
        if not _知乎_parser__looks_like_url(decoded):
            continue
        found.append({'snippet': match.group(0), 'url': decoded, 'note': '链接原文被 URL 编码了一次，已解码'})
    probe_text = original
    if not found and '%' in original:
        decoded_all = _知乎_parser_unquote(original)
        for match in _知乎_parser__URL_RE.finditer(decoded_all):
            raw = _知乎_parser__trim_url(match.group(0))
            if raw:
                found.append({'snippet': raw, 'url': raw, 'note': '输入整体被 URL 编码，已解码一次'})
        probe_text = decoded_all
    deduped: list[dict] = []
    seen_urls: set[str] = set()
    for item in found:
        if item['url'] in seen_urls:
            continue
        seen_urls.add(item['url'])
        deduped.append(item)
    if not deduped:
        return _知乎_parser_ParseResult(original, [_知乎_parser__unmatched(original.strip(), '未在输入中找到可识别的链接')])
    remainder = probe_text
    for item in deduped:
        snippet = item['snippet'] if item['snippet'] in remainder else item['url']
        if snippet in remainder:
            remainder = remainder.replace(snippet, ' ', 1)
    has_context = any((ch.isalnum() for ch in remainder))
    matches: list[_知乎_parser_LinkMatch] = []
    for item in deduped:
        link = _知乎_parser__parse_one(item['url'], item['snippet'])
        if item['note']:
            link.notes.insert(0, item['note'])
        if has_context:
            link.source_form = 'share_text'
        matches.append(link)
    return _知乎_parser_ParseResult(original, matches)
_知乎_parser_parse = parse
del parse

def _parse_one(url: str, raw_snippet: str) -> _知乎_parser_LinkMatch:
    try:
        split = _知乎_parser_urlsplit(url)
        host = (split.hostname or '').lower()
        split.port
    except ValueError:
        return _知乎_parser__unmatched(raw_snippet, '链接格式不合法', url=url)
    scheme = split.scheme.lower()
    if scheme in ('zhihu', 'zhvip'):
        route = '/' + (split.netloc + split.path).lstrip('/')
        if _知乎_parser__is_paid_share_path(route):
            return _知乎_parser__paid_share_match(url, raw_snippet)
        paid_ids = _知乎_parser__paid_ids_from_path(route)
        if paid_ids:
            return _知乎_parser__paid_content_match(url, raw_snippet, paid_ids, 'deeplink')
        resource = _知乎_parser__resource_from_deeplink(split.netloc, split.path)
        if resource and scheme == 'zhihu':
            return _知乎_parser__matched(resource, url, raw_snippet, link_form='deeplink')
        return _知乎_parser__unmatched(raw_snippet, f'{scheme}:// 深链路径无法推导资源类型', url=url, link_form='deeplink', source_form='deeplink')
    if host not in _知乎_parser__ZHIHU_HOSTS:
        return _知乎_parser__unmatched(raw_snippet, '非知乎域名', url=url, link_form='unknown', source_form='unknown')
    if host == 'link.zhihu.com':
        target = _知乎_parser__unwrap_target(url)
        if target is None:
            return _知乎_parser__unmatched(raw_snippet, '知乎包装链接没有唯一受支持的官方目标', url=url, link_form='short_link', source_form='short_link')
        result = _知乎_parser__parse_one(target, raw_snippet)
        result.notes.insert(0, '仅本地解开官方 target 包装，目标查询串保持原样')
        return result
    if (scheme == 'https' and split.netloc.lower() == 'story.zhihu.com'
            and not split.fragment):
        landing = _知乎_parser_re.fullmatch('/mvip/polymeric/content/([0-9]{8,30})/?', split.path)
        if landing:
            return _知乎_parser_LinkMatch(
                status='matched', source_form='web', link_form='paid_landing',
                resource_type='paid_landing', ids={'content_id': landing.group(1)},
                raw_url=raw_snippet, url=url, matched_text=raw_snippet,
                notes=['官方聚合落地页须读取其明确章节目标，入口内容编号不是书号'])
    if _知乎_parser__is_paid_share(host, split.path):
        return _知乎_parser__paid_share_match(url, raw_snippet)
    paid_ids = _知乎_parser__paid_ids_from_path(split.path, allow_xen=scheme == 'https' and split.netloc.lower() == 'www.zhihu.com')
    if paid_ids:
        return _知乎_parser__paid_content_match(url, raw_snippet, paid_ids, 'web')
    resource = _知乎_parser__resource_from_web_path(split.path)
    if resource:
        return _知乎_parser__matched(resource, url, raw_snippet, link_form='web')
    if host in _知乎_parser__SHORT_LINK_HOSTS:
        share_code, utm_params = _知乎_parser__query_info(url)
        return _知乎_parser_LinkMatch(status='matched', source_form='short_link', link_form='short_link', resource_type='short_link', raw_url=raw_snippet, url=url, share_code=share_code, utm_params=utm_params, matched_text=raw_snippet, notes=['短链需二次跳转才能拿到资源 ID，未做 ID 猜测'])
    return _知乎_parser__unmatched(raw_snippet, '知乎域名但路径无法解析出资源类型', url=url, link_form='web', source_form='unknown')
_知乎_parser__parse_one = _parse_one
del _parse_one

def _unwrap_target(url: str) -> str | None:
    """最多解四层官方 target；每层只做一次表单解码，不访问网络。"""
    seen = set()
    current = url
    for depth in range(5):
        if (not isinstance(current, str) or not current or len(current) > 16384
                or any(ord(char) <= 32 or ord(char) == 127 for char in current)
                or current in seen):
            return None
        seen.add(current)
        try:
            parts = _知乎_parser_urlsplit(current)
            if (parts.scheme.lower() != 'https' or parts.username is not None
                    or parts.password is not None or parts.port not in (None, 443)
                    or parts.fragment):
                return None
            host = (parts.hostname or '').lower()
            if host == 'link.zhihu.com':
                if depth == 4 or parts.path not in ('', '/'):
                    return None
                params = _知乎_parser_parse_qsl(parts.query, keep_blank_values=True, max_num_fields=64)
                targets = [value for name, value in params if name == 'target']
                if len(targets) != 1:
                    return None
                current = targets[0]
                continue
        except (TypeError, ValueError):
            return None
        if host not in _知乎_parser__ZHIHU_HOSTS:
            return None
        match = _知乎_parser__parse_one(current, current)
        if not match.matched:
            return None
        if match.resource_type == 'paid_landing':
            return current
        if (match.resource_type == 'paid_content'
                and host in {'zhihu.com', 'www.zhihu.com', 'm.zhihu.com',
                             'story.zhihu.com', 'soia.zhihu.com', 'oia.zhihu.com'}):
            return current
        if (match.resource_type == 'article' and host == 'zhuanlan.zhihu.com'
                and _知乎_parser_re.fullmatch('/p/[0-9]{1,30}/?', parts.path)):
            return current
        if (match.resource_type == 'answer' and host in {'zhihu.com', 'www.zhihu.com', 'm.zhihu.com'}
                and _知乎_parser_re.fullmatch('/question/[0-9]{1,30}/answer/[0-9]{1,30}/?', parts.path)):
            return current
        return None
    return None
_知乎_parser__unwrap_target = _unwrap_target
del _unwrap_target

def _resource_from_web_path(path: str) -> tuple[str, dict[str, str]] | None:
    """把网页 path 转为 (resource_type, ids)；无法识别返回 None。"""
    segments = [_知乎_parser_unquote(seg) for seg in path.strip('/').split('/') if seg]
    if not segments:
        return None
    if len(segments) == 4 and segments[0] == 'question' and (segments[2] == 'answer') and _知乎_parser__is_digits(segments[1]) and _知乎_parser__is_digits(segments[3]):
        return ('answer', {'question_id': segments[1], 'answer_id': segments[3]})
    if len(segments) >= 2 and segments[0] == 'people' and segments[1]:
        return ('people', {'people_slug': segments[1]})
    if len(segments) != 2:
        return None
    prefix, value = segments
    rule = _知乎_parser__WEB_TWO_SEGMENT_RULES.get(prefix)
    if not rule or not value:
        return None
    resource_type, id_key = rule
    if id_key != 'people_slug' and (not _知乎_parser__is_digits(value)):
        return None
    return (resource_type, {id_key: value})
_知乎_parser__resource_from_web_path = _resource_from_web_path
del _resource_from_web_path

def _resource_from_deeplink(netloc: str, path: str) -> tuple[str, dict[str, str]] | None:
    """把 zhihu:// 深链转为 (resource_type, ids)。

    兼容 zhihu://answers/123 与 zhihu:///answers/123 两种写法。
    """
    segments = [_知乎_parser_unquote(seg) for seg in (netloc + path).split('/') if seg]
    if len(segments) < 2:
        return None
    resource_type = _知乎_parser__DEEPLINK_SEGMENT_RULES.get(segments[0].lower())
    if not resource_type:
        return None
    value = segments[1]
    if not value:
        return None
    if resource_type == 'people':
        return ('people', {'people_slug': value})
    if not _知乎_parser__is_digits(value):
        return None
    id_key = _知乎_parser__RESOURCE_RULES[resource_type]['id_key']
    return (resource_type, {id_key: value})
_知乎_parser__resource_from_deeplink = _resource_from_deeplink
del _resource_from_deeplink

def _is_paid_share(host: str, path: str) -> bool:
    """判断是否是知识付费/故事的 App 分享入口。

    兼容写法：`/km_paid_content/share`、末尾带斜杠、以及后面追加 token 段。
    """
    if host not in _知乎_parser__PAID_SHARE_HOSTS:
        return False
    return _知乎_parser__is_paid_share_path(path)
_知乎_parser__is_paid_share = _is_paid_share
del _is_paid_share

def _is_paid_share_path(path: str) -> bool:
    normalized = path.rstrip('/').lower()
    return normalized == _知乎_parser__PAID_SHARE_PATH or normalized.startswith(_知乎_parser__PAID_SHARE_PATH + '/')
_知乎_parser__is_paid_share_path = _is_paid_share_path
del _is_paid_share_path

def _paid_ids_from_path(path: str, *, allow_xen: bool=False) -> dict[str, str]:
    """仅匹配完整故事路由，不从追踪参数或任意路径子串猜 ID。"""
    if allow_xen:
        xen = _知乎_parser_re.fullmatch('/xen/market/remix/paid_column/([0-9]{8,30})/?', path)
        if xen:
            return {'book_id': xen.group(1)}
    path = '/' + path.strip('/')
    patterns = ('/manuscript/paid_column/([0-9]+)(?:/([0-9]+))?', '/market/paid_column/([0-9]+)(?:/(?:manuscript|section)/([0-9]+))?', '/paid_column/([0-9]+)/(?:manuscript|section)/([0-9]+)')
    for pattern in patterns:
        match = _知乎_parser_re.fullmatch(pattern, path)
        if match:
            ids = {'book_id': match.group(1)}
            if match.group(2):
                ids['section_id'] = match.group(2)
                ids['chapter_id'] = match.group(2)
            return ids
    return {}
_知乎_parser__paid_ids_from_path = _paid_ids_from_path
del _paid_ids_from_path

def _paid_content_match(url: str, raw_snippet: str, ids: dict[str, str], link_form: str) -> _知乎_parser_LinkMatch:
    book = ids['book_id']
    section = ids.get('section_id')
    canonical = f'https://story.zhihu.com/manuscript/paid_column/{book}'
    deeplink = f'zhihu://market/paid_column/{book}'
    if section:
        canonical += f'/{section}'
        deeplink += f'/section/{section}'
    share_code, utm_params = _知乎_parser__query_info(url)
    return _知乎_parser_LinkMatch(status='matched', source_form=link_form, link_form=link_form, resource_type='paid_content', resource_id=book, ids=dict(ids), params=_知乎_parser__all_query_params(url), canonical_url=canonical, deeplink=deeplink, raw_url=raw_snippet, url=url, share_code=share_code, utm_params=utm_params, matched_text=raw_snippet, notes=['资源 ID 来自链接明文路径，未经过跳转验证'])
_知乎_parser__paid_content_match = _paid_content_match
del _paid_content_match

def _paid_share_match(url: str, raw_snippet: str) -> _知乎_parser_LinkMatch:
    """知识付费分享链接：结构化保留全部参数，只在明文有 ID 时填 ids。"""
    split = _知乎_parser_urlsplit(url)
    params = _知乎_parser__all_query_params(url)
    ids = _知乎_parser__paid_ids_from_params(params)
    share_code, utm_params = _知乎_parser__query_info(url)
    notes: list[str] = []
    if ids:
        notes.append('资源 ID 来自分享链接的明文参数，未经过跳转验证')
    else:
        notes.append('需跳转解析，链接参数不含资源 ID')
    if 'mst' in params:
        notes.append('mst 是服务端分享票据（不透明 token），Web 端不消费它，需 App 侧接口换票')
    if 'fallback_url' in params:
        notes.append(f"fallback_url 已解码为 {params['fallback_url']}")
    if 'km_pst' in params:
        notes.append('km_pst 是旧版分享票据字段，同样需要服务端换票')
    canonical = None
    if ids.get('book_id') and ids.get('section_id'):
        canonical = f"https://story.zhihu.com/manuscript/paid_column/{ids['book_id']}/{ids['section_id']}"
    deeplink = 'zhvip://km_paid_content/share'
    if split.query:
        deeplink += '?' + split.query
    return _知乎_parser_LinkMatch(status='matched', source_form='paid_share', link_form='paid_share', resource_type='paid_content', resource_id=ids.get('book_id'), ids=ids, params=params, canonical_url=canonical, deeplink=deeplink, raw_url=raw_snippet, url=url, share_code=share_code, utm_params=utm_params, matched_text=raw_snippet, notes=notes)
_知乎_parser__paid_share_match = _paid_share_match
del _paid_share_match

def _all_query_params(url: str) -> dict[str, str]:
    """保留全部查询参数（已 URL 解码；同名多值取第一个，空值保留为空串）。"""
    raw = _知乎_parser_parse_qs(_知乎_parser_urlsplit(url).query, keep_blank_values=True)
    return {key: values[0] for key, values in raw.items()}
_知乎_parser__all_query_params = _all_query_params
del _all_query_params

def _paid_ids_from_params(params: dict[str, str]) -> dict[str, str]:
    """从分享参数里提取显式命名的 book/chapter/section id；不做任何推断。"""
    ids: dict[str, str] = {}
    for key, value in params.items():
        normalized = _知乎_parser_re.sub('[_\\-]', '', key).lower()
        target = _知乎_parser__PAID_ID_KEYS.get(normalized)
        if not target or target in ids:
            continue
        if _知乎_parser_re.fullmatch('[0-9]+', value):
            ids[target] = value
    return ids
_知乎_parser__paid_ids_from_params = _paid_ids_from_params
del _paid_ids_from_params

def _matched(resource: tuple[str, dict[str, str]], url: str, raw_snippet: str, link_form: str) -> _知乎_parser_LinkMatch:
    resource_type, ids = resource
    rule = _知乎_parser__RESOURCE_RULES[resource_type]
    id_key = rule['id_key']
    resource_id = ids[id_key]
    values = dict(ids)
    if resource_type == 'people':
        values['people_slug'] = _知乎_parser_quote(values['people_slug'], safe='')
    canonical: str
    if resource_type == 'answer' and 'question_id' not in values:
        canonical = f"https://www.zhihu.com/answer/{values['answer_id']}"
    else:
        canonical = rule['canonical'].format(**values)
    deeplink = rule['deeplink'].format(**values)
    share_code, utm_params = _知乎_parser__query_info(url)
    notes: list[str] = []
    if resource_type == 'answer' and 'question_id' not in ids:
        notes.append('原始链接缺少 question id，canonical 使用 /answer/<id> 形式')
    return _知乎_parser_LinkMatch(status='matched', source_form=link_form, link_form=link_form, resource_type=resource_type, resource_id=resource_id, ids=dict(ids), canonical_url=canonical, deeplink=deeplink, raw_url=raw_snippet, url=url, share_code=share_code, utm_params=utm_params, matched_text=raw_snippet, notes=notes)
_知乎_parser__matched = _matched
del _matched

def _unmatched(raw_snippet: str, reason: str, *, url: str='', link_form: str='unknown', source_form: str='unknown') -> _知乎_parser_LinkMatch:
    return _知乎_parser_LinkMatch(status='unmatched', source_form=source_form, link_form=link_form, raw_url=raw_snippet, url=url or raw_snippet, matched_text=raw_snippet, reason=reason)
_知乎_parser__unmatched = _unmatched
del _unmatched

def _query_info(url: str) -> tuple[str | None, dict[str, str]]:
    """提取 share_code 与全部 utm_* 参数（同名多值取第一个）。"""
    params = _知乎_parser_parse_qs(_知乎_parser_urlsplit(url).query, keep_blank_values=True)
    share_code = None
    utm_params: dict[str, str] = {}
    for key, values in params.items():
        low = key.lower()
        if low == 'share_code':
            share_code = values[0] or None
        elif low.startswith('utm_'):
            utm_params[low] = values[0]
    return (share_code, utm_params)
_知乎_parser__query_info = _query_info
del _query_info

def _trim_url(raw: str) -> str:
    url = raw.strip()
    while url and url[-1] in _知乎_parser__TRAILING_PUNCT:
        url = url[:-1]
    return url
_知乎_parser__trim_url = _trim_url
del _trim_url

def _looks_like_url(text: str) -> bool:
    return text.lower().startswith(('http://', 'https://', 'zhihu://', 'zhvip://'))
_知乎_parser__looks_like_url = _looks_like_url
del _looks_like_url

def _is_digits(value: str) -> bool:
    return bool(_知乎_parser__DIGITS_RE.fullmatch(value))
_知乎_parser__is_digits = _is_digits
del _is_digits

def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    start, end = span
    return any((other_start <= start < other_end for other_start, other_end in spans))
_知乎_parser__overlaps = _overlaps
del _overlaps

# ===== 知乎协议：offline =====

"""离线解码：只凭分享链接本身能拿到什么（不联网、不读登录态）。

结论（2026-11-06 实测 + APK 静态分析，详见 docs/soia_resolution.md 与 logs/samples/）
--------------------------------------------------------------------------------
`soia.zhihu.com/km_paid_content/share` 的 `mst` 是服务端签发的分享票据，
不是本地可逆的密文。整条链路在设备上实测为：

1. 分享时 App 调 `GET https://api.zhihu.com/pluton/products/<book>/paid_column/share?section_id=<section>`，
   由服务端返回带 `mst` 的分享链接；同一本书每次分享的 mst 都不同（5 组样本可证）。
2. 打开链接时 `ShareDecodeFragment` 构造
   `POST https://api.zhihu.com/kmap/share_restore`，线上请求体 `{"scene":"oia", "query_info":…}`。
3. 服务端返回 `{"statusCode":200,"message":"","data":{"router":"zhihu://market/paid_column/<book>/section/<section>?…"}}`，
   App 再用 `router.o->o(context, data.router)` 打开 SipHostActivity，
   落地页的 `business_id` / `track_id` 就是 book / section。
4. 对照：无效 mst 的响应体只有 90 字节（有效为 338 字节），不跳转阅读器。

结论：mst → book/section 的映射只存在于服务端响应里，本地没有可逆算法。
本模块不猜测、不伪造：
- 链接本身已带故事路径或明确的 bookid / bookId / book_id 等参数时直接解析；
- 否则返回 `ok=False`，`blocked_reason="mst_is_server_side_ticket"`，
  并列出缺失环节与已确认的证据。
- 旧版 `km_pst` 原样保留为票据，返回 `server_side_ticket`；只表示需要换票，
  不表示该旧票据已经通过真实服务端验证。

换票请求/响应的字段模型见 `zhihu_share/share_exchange.py`（纯本地、无硬编码 ID）。
联网入口为 `zhihu_share.decode()` / `get_bookid()`，只依赖标准库和本包源码，
自动建立内存匿名会话。2026-11-19 已用该入口在线验证三本书的新票据，只有
服务端返回成功路由时才提取 ID。
"""
import re as _知乎_offline_re
import urllib.parse as _知乎_导入子模块
import urllib as _知乎_offline_urllib
del _知乎_导入子模块
from dataclasses import asdict as _知乎_offline_asdict, dataclass as _知乎_offline_dataclass, field as _知乎_offline_field
_知乎_offline_parse = _知乎_parser_parse
_知乎_offline_BASE62_RE = _知乎_offline_re.compile('^[0-9A-Za-z]{16,64}$')

@_知乎_offline_dataclass
class OfflineResult:
    url: str
    ok: bool
    params: dict[str, str] = _知乎_offline_field(default_factory=dict)
    mst: str | None = None
    book_id: str | None = None
    section_id: str | None = None
    chapter_id: str | None = None
    landing_url: str | None = None
    blocked_reason: str | None = None
    missing: list[str] = _知乎_offline_field(default_factory=list)
    evidence: list[str] = _知乎_offline_field(default_factory=list)
    notes: list[str] = _知乎_offline_field(default_factory=list)
    km_pst: str | None = None
    ticket: dict[str, str] | None = None

    def to_dict(self) -> dict:
        return _知乎_offline_asdict(self)
_知乎_offline_OfflineResult = OfflineResult
del OfflineResult

def parse_params(url: str) -> dict[str, str]:
    split = _知乎_offline_urllib.parse.urlsplit(url)
    return {key: values[0] for key, values in _知乎_offline_urllib.parse.parse_qs(split.query, keep_blank_values=True).items()}
_知乎_offline_parse_params = parse_params
del parse_params

def decode(url: str) -> _知乎_offline_OfflineResult:
    """复用链接识别规则；单条付费链接有明文 book_id 才算离线成功。"""
    result = _知乎_offline_OfflineResult(url='' if url is None else str(url), ok=False)
    candidates = [match for match in _知乎_offline_parse(url).matches if match.matched and match.resource_type == 'paid_content']
    if not candidates:
        result.blocked_reason = 'not_a_paid_share_link'
        result.missing = ['知乎故事详情链接或 km_paid_content/share 分享链接']
        return result
    if len(candidates) != 1:
        result.blocked_reason = 'ambiguous_paid_links'
        result.missing = ['一次提供一条付费内容链接']
        return result
    match = candidates[0]
    result.url = match.url
    result.params = dict(match.params)
    result.mst = mst = match.params.get('mst') or None
    result.km_pst = km_pst = match.params.get('km_pst') or None
    if mst and mst.strip():
        result.ticket = {'type': 'mst', 'value': mst}
    elif km_pst and km_pst.strip():
        result.ticket = {'type': 'km_pst', 'value': km_pst}
    result.book_id = match.ids.get('book_id')
    result.section_id = match.ids.get('section_id')
    result.chapter_id = match.ids.get('chapter_id') or result.section_id
    if result.book_id:
        result.ok = True
        result.landing_url = match.canonical_url or match.url
        result.notes.extend(match.notes)
        result.notes.append('书籍 ID 来自链接自身的明文路径或参数，无需换票；未联网验证内容')
        return result
    if result.ticket is None:
        result.blocked_reason = 'missing_mst'
        result.missing = ['mst 或 km_pst 参数']
        return result
    result.blocked_reason = 'mst_is_server_side_ticket' if result.ticket['type'] == 'mst' else 'server_side_ticket'
    if result.ticket['type'] == 'km_pst':
        result.missing = ['支持该 km_pst 票据的 App 换票响应及其中的真实书籍 ID']
        result.evidence = ['链接携带旧版 km_pst 票据，但没有明文 book_id', '本地只解析并保留 km_pst 原值，没有将其改名为 mst，也未验证线上换票结果']
        result.notes.append('km_pst 不能作为 bookid；须由对应分享链路换票后再提取 ID')
        return result
    result.missing = ['App 服务端换票接口 POST https://api.zhihu.com/kmap/share_restore 的响应 data.router', '可用的 App 换票会话或请求环境']
    result.evidence = ['mst 为 base62 随机票据，每次分享重新生成，长度/字符集与业务 ID 无关' if _知乎_offline_BASE62_RE.match(mst) else 'mst 为不透明字符串，长度/字符集与业务 ID 无关', '分享时 App 调 GET /pluton/products/<book>/paid_column/share?section_id=<section> 由服务端签发带 mst 的链接', '同一本书多次分享得到的 mst 都不同（logs/samples/ 下 5 组样本，含同一本书的 2 个不同 mst）', '打开链接时 ShareDecodeFragment 构造 POST /kmap/share_restore，线上 body {scene, query_info}', '响应 ShareDecode{statusCode, message, data.router}；statusCode==200 时用 data.router 打开 SipHostActivity', '落地页 structure 日志 key_router_raw_url=zhihu://market/paid_column/<book>/section/<section>?…is_share_data=true，business_id/track_id 即真实 ID', '对照：无效 mst 的换票响应仅 90 字节（有效为 338 字节），且不进入阅读器']
    result.notes.append('未做任何猜测；离线阶段没有可用 ID，换票请求/响应模型见 share_exchange.py')
    return result
_知乎_offline_decode = decode
del decode

def decode_json(url: str, indent: int=2) -> str:
    import json
    return json.dumps(_知乎_offline_decode(url).to_dict(), ensure_ascii=False, indent=indent)
_知乎_offline_decode_json = decode_json
del decode_json

# ===== 知乎协议：share_exchange =====

"""分享票据换票链路的纯 Python 模型（不含任何写死的业务 ID）。

本模块记录的是 2026-11-06 在 127.0.0.1:16384 上实测 + APK 静态分析确认的结构：

    分享链接(soia.zhihu.com/km_paid_content/share?...&mst=...)
        └─ App 打开 → ShareDecodeFragment
              └─ POST https://api.zhihu.com/kmap/share_restore
                    body: {"scene": "oia", "query_info": <分享链接去掉固定前缀后的串>}
                    resp: {"statusCode": 200, "message": "", "data": {"router": "zhihu://market/paid_column/<book>/section/<section>?..."}}
              └─ com.zhihu.android.app.router.o->o(context, data.router)
                    └─ SipHostActivity 阅读器，business_id / track_id 即 book / section

同时实测：分享链接本身是 App 调
    GET https://api.zhihu.com/pluton/products/<book>/paid_column/share?section_id=<section>
由服务端签发的；同一本书每次分享得到的 mst 都不同（见 logs/samples/），
说明 mst 是服务端随机票据，不是本地可逆编码。

因此：
  * `parse_restore_response()` / `parse_router()` 是纯本地、通用的（拿到服务端返回就能还原 ID）；
  * 2026-11-19 已交叉解出 H.d 字符串常量：scene="oia"，query_info 是移除
    完整 `zhihu://km_paid_content/share?` 前缀后的原始查询串（保留百分号编码）；
  * 没有服务端响应时，本模块不会凭空产出 ID。
"""
import json as _知乎_share_exchange_json
import re as _知乎_share_exchange_re
import urllib.parse as _知乎_导入子模块
import urllib as _知乎_share_exchange_urllib
del _知乎_导入子模块
from dataclasses import asdict as _知乎_share_exchange_asdict, dataclass as _知乎_share_exchange_dataclass, field as _知乎_share_exchange_field
_知乎_share_exchange_RESTORE_URL = 'https://api.zhihu.com/kmap/share_restore'
_知乎_share_exchange_PAID_SHARE_PATH = '/km_paid_content/share'
_知乎_share_exchange_RESTORE_OK_STATUS = 200
_知乎_share_exchange_ROUTER_ID_RE = _知乎_share_exchange_re.compile('/(?:market|story)?/?(?:paid_column|manuscript)/(\\d+)(?:/(?:manuscript|section))?/(\\d+)')
_知乎_share_exchange_ROUTER_ID_RE_ALT = _知乎_share_exchange_re.compile('paid_column/(\\d+)/(?:manuscript|section)/(\\d+)')

@_知乎_share_exchange_dataclass
class RestoreRequest:
    method: str
    url: str
    body: dict
    notes: list[str] = _知乎_share_exchange_field(default_factory=list)

    def to_dict(self) -> dict:
        return _知乎_share_exchange_asdict(self)
_知乎_share_exchange_RestoreRequest = RestoreRequest
del RestoreRequest

@_知乎_share_exchange_dataclass
class RestoreResult:
    ok: bool
    status_code: int | None = None
    message: str | None = None
    router: str | None = None
    book_id: str | None = None
    section_id: str | None = None
    error: str | None = None
    notes: list[str] = _知乎_share_exchange_field(default_factory=list)

    def to_dict(self) -> dict:
        return _知乎_share_exchange_asdict(self)
_知乎_share_exchange_RestoreResult = RestoreResult
del RestoreResult

def to_deeplink(share_url: str) -> str:
    """soia 分享页 → App 可解析的 zhihu:// 深链（与 RouterPortalActivity 的入参一致）。"""
    parts = _知乎_share_exchange_urllib.parse.urlsplit(share_url)
    if parts.scheme in ('zhihu', 'zhvip'):
        return _知乎_share_exchange_urllib.parse.urlunsplit(('zhihu', parts.netloc, parts.path, parts.query, ''))
    if parts.hostname in {'soia.zhihu.com', 'oia.zhihu.com', 'story.zhihu.com'}:
        return 'zhihu://' + parts.path.lstrip('/') + ('?' + parts.query if parts.query else '')
    return share_url
_知乎_share_exchange_to_deeplink = to_deeplink
del to_deeplink

def query_info(url: str) -> str:
    """ShareDecodeFragment 里 queryInfo 的来源：把入参 URL 的固定前缀替换为空串。

    2026-11-19 从 H.d 常量解出完整前缀 `zhihu://km_paid_content/share?`。
    HTTPS 与 zhvip 输入先规范化为同等的 App 深链；queryInfo 只保留查询串。
    不解析/重编码查询参数，避免改动 mst、参数顺序和 fallback_url 编码。
    """
    parts = _知乎_share_exchange_urllib.parse.urlsplit(url)
    return parts.query
_知乎_share_exchange_query_info = query_info
del query_info

def build_restore_request(share_url: str, scene: str='oia') -> _知乎_share_exchange_RestoreRequest:
    """构造换票请求；scene 与前缀已由 APK 字符串常量交叉验证。"""
    body = {'query_info': _知乎_share_exchange_query_info(share_url), 'scene': scene}
    return _知乎_share_exchange_RestoreRequest(method='POST', url=_知乎_share_exchange_RESTORE_URL, body=body, notes=["scene='oia'、query_info 仅原始查询串，依据 2026-11-19 H.d 常量与 JsonProperty 字段注解", '换票的加密正文携带 X-Zse-93，省略 X-Zse-96'])
_知乎_share_exchange_build_restore_request = build_restore_request
del build_restore_request

def parse_restore_response(text: str) -> _知乎_share_exchange_RestoreResult:
    """解析 /kmap/share_restore 的响应 JSON（字段名来自 APK 的 ShareDecode / ShareDecode$Data）。

    设备实测响应是 snake_case（`status_code`/`data.router`），APK 反序列化模型用
    camelCase（`statusCode`），这里两者都兼容。
    """
    try:
        payload = _知乎_share_exchange_json.loads(text)
    except Exception as exc:
        return _知乎_share_exchange_RestoreResult(ok=False, error=f'响应不是合法 JSON: {exc}')
    if not isinstance(payload, dict):
        return _知乎_share_exchange_RestoreResult(ok=False, error='响应 JSON 顶层必须是对象')
    status = payload.get('status_code', payload.get('statusCode'))
    message = payload.get('message')
    data = payload.get('data') or {}
    router = data.get('router') if isinstance(data, dict) else None
    result = _知乎_share_exchange_RestoreResult(ok=False, status_code=status, message=message, router=router)
    if status != _知乎_share_exchange_RESTORE_OK_STATUS:
        result.error = f'status_code={status} message={message!r}'
        return result
    if not isinstance(router, str) or not router:
        result.error = 'status_code=200 但 data.router 为空'
        return result
    ids = _知乎_share_exchange_parse_router(router)
    if ids:
        result.book_id, result.section_id = ids
        result.ok = True
    else:
        result.error = f'router 无法解析出 book/section: {router!r}'
    return result
_知乎_share_exchange_parse_restore_response = parse_restore_response
del parse_restore_response

def parse_router(router: str) -> tuple[str, str] | None:
    """从 router 字符串还原 (book_id, section_id)。

    实测形态（structure 日志 key_router_raw_url）：
      zhihu://market/paid_column/<book>/section/<section>?appkey=...&is_share_data=true...
    兼容 manuscript 变体与 https://www.zhihu.com/market/... 形态。
    """
    if not isinstance(router, str) or not router:
        return None
    decoded = _知乎_share_exchange_urllib.parse.unquote(router)
    for pattern in (_知乎_share_exchange_ROUTER_ID_RE, _知乎_share_exchange_ROUTER_ID_RE_ALT):
        m = pattern.search(decoded)
        if m:
            return (m.group(1), m.group(2))
    return None
_知乎_share_exchange_parse_router = parse_router
del parse_router

def decode_with_response(share_url: str, response_text: str) -> _知乎_share_exchange_RestoreResult:
    """端到端：分享链接 + 服务端响应 → book/section。全部逻辑在本地，无硬编码 ID。"""
    result = _知乎_share_exchange_parse_restore_response(response_text)
    if result.ok:
        result.notes.append(f'输入链接: {share_url}')
        result.notes.append('ID 来自服务端 data.router，本地仅做字段解析')
    return result
_知乎_share_exchange_decode_with_response = decode_with_response
del decode_with_response

def explain(share_url: str) -> dict:
    """说明这条链接在本地能算什么、必须依赖服务端哪一步。"""
    req = _知乎_share_exchange_build_restore_request(share_url)
    return {'input': share_url, 'local_possible': False, 'local_steps': ['识别链接形态与参数（package / channel_id / appkey / ustkn / fallback_url / mst）', '把 soia 分享页转成 App 深链 zhihu://km_paid_content/share?...', '构造线上换票请求体 {scene, query_info}', '解析换票响应并正则还原 book/section'], 'server_steps': ['POST /kmap/share_restore 处理 mst/km_pst 票据，成功时从本次 data.router 提取 ID'], 'request': req.to_dict()}
_知乎_share_exchange_explain = explain
del explain

# ===== 知乎协议：reader_crypto =====

"""Reader script_type=1 key unwrap and content decode, without APK/native I/O.

Constants originate from the inspected liblayoutkit.so (SHA256
02ca90bdb60b734d90ab9c4fc3cbea3a01ae1e89b277673212bbb55c8a1509fa).
The inverse block, CBC wrapper and IV derivation have independent original
ARM64 reference vectors. This module only decodes a supplied response paired
with its own request key; it does not request or grant content access.
"""
import base64 as _知乎_reader_crypto_base64
import hashlib as _知乎_reader_crypto_hashlib
import hmac as _知乎_reader_crypto_hmac
import struct as _知乎_reader_crypto_struct
import zlib as _知乎_reader_crypto_zlib
_知乎_reader_crypto_decrypt_cbc = _知乎_aes_cbc_decrypt_cbc
_知乎_reader_crypto__CONSTANTS_B85 = 'c-j@yhawP+0)WwqM5Iz7LP|zSnnpws2@OP(Bn^c`WJLo}DG@0RmC-aZn;I(mB`sS~T6T&ky5BwTa0FzO=ULjg1cb(3&3|5A-x2?(EF~kn>Dh8IgZV+qjuIVbodfNR)n?@@6zscFUnw#|u<^ms+{#Nvzr3vGIIBkMJh?AW(-PM0n07)@(s-3$lD}cJvYUf^gPvG*PsZVb9myemE#-OQ8if+BF>6gUi*#({w`f?#*X{n>Ahs{_a=6K!4GOUa>LPXxy)}gwGS}XF`mKFXN?lxpv%;jnxu%(`w8zJc2z2hUs2*0IRvd1A^m>hWcTt;s-sCfG(|xVBm-QTcm^?gN_p5EtLg^@#&l=LUeg^Tz7q^E$OYa}@QuTvS&ZWZMLqU}bv}|MKH@|X;Gtu>vu`QaGl@co0(e_y1N@0_lal$K~o>sxV>6bPC%M!2s7ToE0Jz7J0;W}UYyM>?r4N0tw-RmZ+6rg7+HK3s=BK=*Od7t+(-R<h9T<SVQic^KM=e4f#FqDp0Qg0iUec|cPkiar?Er%%C_45y1s}$~f_*o`LDZy>J_nN5gH%aM{%_S=Zbq#$cxl6osk2lp0lC~?Fkd+)fu;YvGjga3B75T!dFJ!mIFEg3*C)zD&wVASBw%m*0#MXC1n^a`20%n{uPud*vD7RPi{cs5-T~j-!U7>MTZa=7P{26BE?Ix9=r6REAV_#KiVosjJT;(`9Z<kKPmtswcg`tVwmT^;@?d6(vL~Gjbg%u2*-fDC+{-N_>Y1`{wJyj}NqVI#kF8o=RtKt%GSlA-lP$h8Q#z!e+Yj3u3l#D^4vG28k{bi9#B{riPb#mezb3&|t3r!5H)k*p;Sz_cGfA)%hxr)fj_Az14^c$U*WEFI)?cZT9mTFRS(kV|<p>^Aey^8ODr3uvg%qmofOScHV?^>WEYw}$@szR~dYh9A`<ev^{k#7Q`gw3<vzde~@?|M_=^NZNoZ!AQ5lrJ9Gl@hzSSz@+p>G-T4172BqhI=eNJ-hTnj>KR03DtumQ?2?+<Zc@|X`b_LOSTCYoK{!yQ9s(<V)Pxm|BiZGohsC+DEZVeCcn`#agNUc>zaQ9i<f+@cv|=9QtY!`o_9>QY5P{zNB!Aqd}Q*}@N+{mex7;1Y~K~Hymg;W7z`Y)wpz2v<$72A>0F7Vw8Ss(N<_YAYSsG9Ja6;k_HV<Mn%$cN3br@e%D$d3Yi-=oIi1axn{He)%aI(`AJVgT&}{Pq8Wy)+D!;9oZ#B}|<lu~K!Rez?FS{Kd{O@sevS|K;lpS^+175sY{-3Kt>D{86pPkf$`!>$~Hd<H4=!wvni;9sQE2b@ezSE&$qLOO&N_pW030KA4_4UTxFHfKJFtqLL{@yJgb?l`hqz<oIs3MT%<2Y~pqGPZ8*AHoRE)4Ttx+ieN$x|2Z9SZvUVM@DL*#^1lm|tVp`0nxZl3r?2<8Y(dVv>ro_mk%j3pccEz3RWi+wa-3_KB7ayF89d4(Pw7w!*Q=@Lj~_V=o@RaGSV#)Y>bvzF*6Vs|)!y-+b@AbIt$ufB&-j_?Q_sub&jD4*50QHoSha<Dd`S0VlTYJ~ch}a74lW)|Cn4lD!tyP3cUUu4`9Udf&OU=#I7N0Lj!z{u4HcHJtu(!EpYY11)ziiS}HHvKnz@?xtHS)n{I@>8*V3qr0zhkM`ka(M0+8F}_a8k#dSY`}JJ1ZhZb1fAOZk=SPd(Q`a96>Wz4LUC-_8qvEy_&6_(9DOCKd@?FzjvD^A(Otzv++m?%cXXL~RuG_k32raE#T`W1&BL2I<SC@LNZ%e8U<O^=UAV2j%Sm9rD;h?)8W-in@DW4jyvO`a?%`D@gs(tW18>vj?Wp0`q#|+$lM}4i<MeQ52HjfZralT=pwm`(cSF=2A?ahNbJx<Qe+oEYGApZD^W@XOEVQU<`?B04D`O(#S==Ynrbd4W*x0D7g^awOq5Vu}v)0~_+6Fyn)4g7J!$uDiuxf9b?l`Ptr(xM^#T5#f><Ez#MtvnH}w65Xm{gZ=N9c*>3`J?)9*k$vl>osgXhz16j?YkLUJUrECn$qMTJByG%S6@44TsXc~;@*$mX~(?X(neY?c>8hu*y^c;_6j#s2KGtxZ_Zx!yW)|p_~|Wvhewx7O?!TDsFA;Kw$tO1-{U?mjw>?}8u&9tPTjO8YWDmy8)VvD@4S<kb^X%xM18TXy7$ZXe_b-<Y0C_y<&JkBr>)*NW@vxR>&lvkJ^JsT{fDT`XD@O)x|Gk)xT<6IOh#~Cl1}0$F`r!vc9k7T`S$b7h!=uiLJt-m+I7EiuH2erUB`I~MYl@ZIag`zakxEX!}+xXqBeUqmxm|_cb*zH=<Qy`<dS{ypRO&4o!vK~tTA@e*;k8)2g>I~C(P^~zoV)4uyFUevDWUnll~aId7Ae?ZF#@{F{hb50ai&;PeNt4uN>t$BLB4O?n|Z}vaQCww{j*|=gW#bu>UnhVBpJ0@7lAYCqA;4G>QE@C;YTXliIKI^A4mtNY{)sxSTe+_-N-jslgQ=Pq}~Yi~M9%zhh6j$&ICdKkV)P7pZqmMZ~x^Okv9I>4QVNR4+db&N91bawtLg<B}|`^l?|ldq#&XcO6|Y{OdIzv$Cag;zw?}Jz+(_`)HZ>JHy&VE{uA2=D?b*8;=hCS-+)8dr|q(Z_g(W`>XRLW9nkh>hNE|Gm=h?9o%7>tDkxFt5MbEx9jhPd|&cro$Fn7!!Z&smrt2@N!j@K+3VTjZ3lz?Cb(C3sEoJTmOpmeD%ou^>$dB6?OZlsQs%L_MYq**R#*-?nNjqhv2^zB+IO!C_SL1#P7Iy8(|FXlSEYaE523#={iW&eK>tbfe?tEa^!KO#Gx}T7|2X|`(Z7lQo9X|8{-fyso&I(7H>ZCy{lCzE2K|fZKb-!P>EBKN-Sj_9|5o}Z(|-#6b?JYf{&(mvN&gA-KTZGn^uJ60EA&4?|CRK&p}!CP_t0OI{xS5Ar2l^U-=P0R`ah!odiqDu-;Mrl^xsMUpY(61|4aJ2(7%uV1@zaT|7!YM(Els_ztKOR{_^xMq<;|o7t%kK{(AJ!pnov^GwH8M|LyeGqW>)Vub{s+{a?}Fp8g*6-$H+J`d89_4gKHJzl;8F=>LQMgXnKSe<AwMq5od`JJJ6f{Y&WILVrQ}ucH46`Zv&jF#VnB|B(Jq>HmTLX7n$n|1|pB(f=y_FVO!U{g2UqB>g|qe=7ZN(qDr9%jj=Qe?R(5(SIoYv+4hv{&DmlNPl(u&!)c&{om3568**KUrzra^jD()WBQMw|7-g9{Qp1wqv)SY|MT>>qW?Vlf1>{a`lrx;1pPzlzl;8I^mnBHR{B@b|2F;C(%*~z3iKaFe?|Jo(?6E}W%NHw|3LaD(0>R0h3Rii|3CE4qkljBXVO23{<8G<q`xcuJLum_|7!X_puYh9z3D%Z{wDMfr@tEg5757c{%Q2@q<;ndKhxic{^|7pOaFiLSD}9x{ioAkmHt`uKSci}^dCq6X!?()|26tArT-@S2hjgL{YB`1hW;DrUr+x<^nXr&9r`b(|1bKVqQ5EqkJA4#{X^)#j{b)9Urv8z`d_F2LHfJXe?0xi(tjKM_31x={&VS{L;sWXZ=`=M{rAy7k^aW?FQxw;`Y)yb4f?Cl|2h3z=)Z&h%jn-ge@XhQ(ch5%$LQ}y|F!hLM*k4{@1_4g`md(H4gFQ=Z%cni`UlYe6#XOUzmoo5^zWp<9sQl@Z%zMH`fs5B7y7@U|0ViI(SI)e)#=|$e_i@((?5~^zVw%)zaITR)Bh&@7t{X;{a@1mEd5L9e~A87^sk_Q4E@{ae}?|o=`Te8V*1C^--Z55=r2hBsr3I#|GV_pp?^6273u$w{`cswO#hAazeE3v^xsVX^Yj;>|1A2O)Bhy>HR=DD{yFq_puY$GTj?K1|2+CHr2hi?Z=(MM`UleAkNzj<zli=C^q)xob@Y#>|5f_0qJItjhtYpM{YB}&kN(5yuS9<f`oE_Car*zDzc>9Y=|7(Sh4fFMe?R?y(_ftahv`3!{zmk7qW?Jhm(l+x{Y~jVpZ@Lim!SW2`fsKGe)>P9|8n}L(SIoYE9tNQ|Nr#Qq<;tfXVCu{{gdb~M*m&(|3?28^gl@d`}AK!|9SM6roR^bhtPij{hR48O#eajPp1DT`p>3+BmG~|U!MLm>EA^EZu+~^-+=xP=<iSe9{Nkse>?q0(0@1mW$Ay5{`vH`r~g3u*V6wH{bT8Wn*P7&pHBag^dC+CbM*g6|33QH)8B;tALt)Re-ZjC(0?%fFVo+Q{t5KYqW=~8hta=){yy}dL;u_Ke^39N^uIv=1N1*i|1I<{r~hR7KcT-T{e$U0mj1c)|4RS2^#4wOSNe~k{}lQg(?6U3LG-VtzZLzr(O-uCUG$$s|04RYpnnGaOX>fP{&n;ZrT-}U|DnGh{VnL<On+tiKcxRw`g_yAo&LM%KY;!#=>LxXFX%s!{#WRqMgMQ~zeoT5^gmAj*YqDk|8V*bqW=l{Pp5wY{S)ZFi2h0RucLn{{Y~jViT+~rzd-*3^cSVS75z8Se<uAa>A#Quhv_d*e<%7Y(%*&t|L8A3e|P!|(f>OAAJJcv{tEQ>rT=dFXVZTR{pILyOaG<xm!$u9`q$IHivHW_|A7AH^#4Hrlk``ie;fT(>2E{-W%M6Ie|7q6(|-j08|WWFe^2@c(|<1g4e9@d{v+w{MgJr8KScj@`ro3z2mRydKZpLG=>LQMY4o2)|BdvQrvDxK2hm@N{`cvBkp6$@f0_Oo^be%}P5P(Oe=_|;=<iJbwe;_$zZ?A*(0?rb?dd;|{+sDvLI2bAA5H(~^!KO#WBPxjzX|<g=-)&CGxT?*|1A0^(qEVUU+LdMe@FVSrhh;EYv}*}|NrU#jQ(Bpze;}@`s>i&hyG>s|4DyA`WMo_k^af_Ur2vD`tPCt2Kq<QznuP^^nXkL68c}Ge;@s0>A#r%dGzn5e=Ysb(La~|Z|JW^|6}wIp#Ky4ucUuI{V&nKmHs*Om!<zN`oE<AS^8Vk|1<qX=zpI64)iyme=+@~=zog-k@Vj|{~Pq*OMgB38`FOZ{X^;hl>Qg#FHC<e`j4moa{3RazZw1G=|6$~(ew|a|0w#eq5n|&H_`tn{fE&%gZ|a@pF#h@^w+1q5&hTGe+m8X(qDr9^XUJZ{^IoiOaBh~Z=?Sz`mdw^PWork|2F+C>0d<u+4O%!{}lR9rT;kk&sVdy_EK+BUvF<Z;nc6KADvp_GZNCmVpF9Yw^eoM)tOaPHQcElzePGqA-^f8OmpPi;+%})AYWChTgO)qF}1VWtn$xAdxyECt)Z~!RL|NcD?)XLy{(+OFXN7jjzC7R$ba>BJrhJ*%lmt7Ec)<3VO)~_3dw}bp_At&*Ni#Td$MAAv+C|Kc1oH35fNF2gI1b$?K*Y1RqBzMhv$jXDewIK{k}SNNZ-@x*FJGZC^t2)>wg5EPDl'
_知乎_reader_crypto__RAW = _知乎_reader_crypto_zlib.decompress(_知乎_reader_crypto_base64.b85decode(_知乎_reader_crypto__CONSTANTS_B85))
_知乎_reader_crypto__FIRST, _知乎_reader_crypto__ROUND, _知乎_reader_crypto__LAST, _知乎_reader_crypto__SBOX = (_知乎_reader_crypto__RAW[i:i + 256] for i in range(0, 1024, 256))
_知乎_reader_crypto__TABLES = tuple((_知乎_reader_crypto_struct.unpack_from('<256I', _知乎_reader_crypto__RAW, 1024 + 1024 * i) for i in range(4)))
_知乎_reader_crypto__KEYS = _知乎_reader_crypto__RAW[5120:]
del _知乎_reader_crypto__RAW

class ReaderDecodeError(ValueError):
    pass
_知乎_reader_crypto_ReaderDecodeError = ReaderDecodeError
del ReaderDecodeError

def _xor(left: int, right: int, table: bytes) -> int:
    return table[left & 240 | right >> 4] >> 4 << 4 | table[(left & 15) << 4 | right & 15] >> 4
_知乎_reader_crypto__xor = _xor
del _xor

def decrypt_key_block(block: bytes) -> bytes:
    """The Reader-specific LAES inverse; no Java pre/post substitutions."""
    if not isinstance(block, bytes) or len(block) != 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader block must contain 16 bytes')
    state = [_知乎_reader_crypto__xor(value, key, _知乎_reader_crypto__FIRST) for value, key in zip(block, _知乎_reader_crypto__KEYS)]
    for round_index in range(1, 10):
        mixed = []
        for column in range(4):
            words = [_知乎_reader_crypto__TABLES[row][state[(4 * column - 3 * row) % 16]] for row in range(4)]
            for shift in (24, 16, 8, 0):
                value = words[0] >> shift & 255
                for row in range(1, 4):
                    value = _知乎_reader_crypto__xor(value, words[row] >> shift & 255, _知乎_reader_crypto__ROUND)
                mixed.append(_知乎_reader_crypto__xor(value, _知乎_reader_crypto__KEYS[16 * round_index + len(mixed)], _知乎_reader_crypto__ROUND))
        state = mixed
    return bytes((_知乎_reader_crypto__xor(_知乎_reader_crypto__SBOX[state[(index // 4 * 4 - 3 * (index % 4)) % 16]], _知乎_reader_crypto__KEYS[160 + index], _知乎_reader_crypto__LAST) for index in range(16)))
_知乎_reader_crypto_decrypt_key_block = decrypt_key_block
del decrypt_key_block

def derive_iv(trans_key: str, strategy: str) -> bytes:
    if not isinstance(trans_key, str) or not isinstance(strategy, str):
        raise _知乎_reader_crypto_ReaderDecodeError('Reader request key and strategy must be strings')
    source = trans_key.encode('utf-8')
    if len(source) != 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader request key must contain 16 UTF-8 bytes')
    mode = len(strategy.encode('utf-8')) // 3
    if mode == 1:
        values = (value ^ 107 for value in source)
        transformed = bytes((value - 3 if value > 2 else value for value in values))
        return _知乎_reader_crypto_hashlib.sha256(transformed).digest()[:16]
    if mode == 2:
        transformed = bytes(((value + 5 if value % 2 == 0 else value - 1) & 255 for value in source[::-1]))
        return _知乎_reader_crypto_hmac.new(transformed, transformed, _知乎_reader_crypto_hashlib.sha256).digest()[:16]
    transformed = bytes(((value + 5 ^ 124) & 255 for value in source))
    return _知乎_reader_crypto_hashlib.sha1(transformed).digest()[:16]
_知乎_reader_crypto_derive_iv = derive_iv
del derive_iv

def decrypt_key_blocks(data: bytes, iv: bytes, *, trim: bool=False) -> bytes:
    if not isinstance(data, bytes) or not data or len(data) % 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader key ciphertext must be nonempty and block aligned')
    if not isinstance(iv, bytes) or len(iv) != 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader key IV must contain 16 bytes')
    output = bytearray()
    previous = iv
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16]
        clear = _知乎_reader_crypto_decrypt_key_block(block)
        output.extend((left ^ right for left, right in zip(clear, previous)))
        previous = block
    result = bytes(output)
    if trim:
        padding = result[-1]
        if padding <= 16 or len(result) > padding:
            result = result[:len(result) - padding]
    return result
_知乎_reader_crypto_decrypt_key_blocks = decrypt_key_blocks
del decrypt_key_blocks

def _base64(value: str) -> bytes:
    if not isinstance(value, str):
        raise _知乎_reader_crypto_ReaderDecodeError('Reader ciphertext must be a Base64 string')
    try:
        compact = b''.join(value.encode('ascii').split())
        return _知乎_reader_crypto_base64.b64decode(compact, validate=True)
    except (ValueError, UnicodeEncodeError) as error:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader ciphertext is not valid Base64') from error
_知乎_reader_crypto__base64 = _base64
del _base64

def unwrap_key(article_code: str, trans_key: str, strategy: str) -> bytes:
    ciphertext = _知乎_reader_crypto__base64(article_code)
    if len(ciphertext) != 32:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader article_code must decode to 32 bytes')
    key = _知乎_reader_crypto_decrypt_key_blocks(ciphertext, _知乎_reader_crypto_derive_iv(trans_key, strategy), trim=True)
    if len(key) != 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader article_code did not unwrap a 16-byte AES key')
    return key
_知乎_reader_crypto_unwrap_key = unwrap_key
del unwrap_key

def decode_script(script: str, article_code: str, strategy: str, trans_key: str) -> str:
    """Decode the raw type-1 script field, paired with this request's key.

    Java wraps this field directly in <Encryption>; native then decodes its
    Base64 once. The first 16 bytes are the ordinary AES-CBC IV.
    """
    key = _知乎_reader_crypto_unwrap_key(article_code, trans_key, strategy)
    payload = _知乎_reader_crypto__base64(script)
    if len(payload) < 32 or len(payload) % 16:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader script has invalid IV/ciphertext length')
    clear = _知乎_reader_crypto_decrypt_cbc(payload[16:], key, payload[:16])
    padding = clear[-1]
    if not 1 <= padding <= 16 or clear[-padding:] != bytes([padding]) * padding:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader content padding is invalid')
    clear = clear[:-padding]
    if not any((marker in clear for marker in (b'<p', b'</p>', b'<img'))):
        raise _知乎_reader_crypto_ReaderDecodeError('Reader content does not contain its expected markup')
    try:
        return clear.decode('utf-8')
    except UnicodeDecodeError as error:
        raise _知乎_reader_crypto_ReaderDecodeError('Reader content is not UTF-8') from error
_知乎_reader_crypto_decode_script = decode_script
del decode_script

# ===== 知乎协议：content =====

"""Read the plain text provided by Zhihu's public story reader."""
import base64 as _知乎_content_base64
from collections.abc import Mapping as _知乎_content_Mapping
from dataclasses import dataclass as _知乎_content_dataclass
from html.parser import HTMLParser as _知乎_content_HTMLParser
import json as _知乎_content_json
import math as _知乎_content_math
import re as _知乎_content_re
import secrets as _知乎_content_secrets
import struct as _知乎_content_struct
import threading as _知乎_content_threading

@_知乎_content_dataclass(frozen=True)
class StoryContent:
    """Decoded response; is_preview is a legacy hint, not proof of truncation."""
    bookid: str
    section_id: str
    title: str
    authors: tuple[str, ...]
    text: str
    is_preview: bool
    preview_evidence: tuple[str, ...] = ()
    content_completeness: str = 'unknown'
    is_finished: bool | None = None
    word_count_text: str = ''
_知乎_content_StoryContent = StoryContent
del StoryContent

class StoryContentError(RuntimeError):

    def __init__(self, reason: str, detail: str, http_status: int | None=None, *, error_code: int | None=None):
        super().__init__(detail)
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code if type(error_code) is int and abs(error_code) < 10**12 else None
_知乎_content_StoryContentError = StoryContentError
del StoryContentError
_知乎_content__MANUSCRIPT_RSA_MODULUS = int('d04f1c10920d4cc202e85268bf9841c132ed478ad062b069725b49a9fa5dc0779cd7eb981b1d8c04eae45023d2b87433825c84372d2ad1728e4dc1d1db97e3013c554e97ec79ac73394fca8feb6a4545ffb809fc78fa7eeddb30ada6bceca3146dbf68aab4eaf043d410a1d779161531f4bd62554aab2a02819470399ae42add', 16)
_知乎_content__MANUSCRIPT_RSA_EXPONENT = 65537
_知乎_content__TRANS_KEY_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
_知乎_content_PUBLIC_REFERENCE_WINDOW_WIDTH = 360

def _reader_float32(value: float) -> float:
    try:
        return _知乎_content_struct.unpack('>f', _知乎_content_struct.pack('>f', value))[0]
    except OverflowError:
        return _知乎_content_math.copysign(_知乎_content_math.inf, value)
_知乎_content__reader_float32 = _reader_float32
del _reader_float32

def resolve_reader_window_width(window_width: int | None, *, width_pixels: int | None=None, system_density: float | None=None) -> int:
    """Reference 11.17 s.u -> d3.e -> bootstrap.e.b width resolution.

    An explicit Java Integer passes through, including zero/negative values.
    None selects App-like calculation from supplied Android provider outputs:
    application Resources.widthPixels and Resources.getSystem().density.
    width_pixels=None models a null Context (d3.e returns zero); density is
    still required. No host display lookup or silent reference360 fallback.
    """
    if window_width is not None:
        if type(window_width) is not int:
            raise TypeError('window_width must be a Java int or None')
        if not -(1 << 31) <= window_width < 1 << 31:
            raise ValueError('window_width is outside the Java int range')
        return window_width
    if width_pixels is not None:
        if type(width_pixels) is not int:
            raise TypeError('width_pixels must be a Java int or None')
        if not -(1 << 31) <= width_pixels < 1 << 31:
            raise ValueError('width_pixels is outside the Java int range')
    if system_density is None:
        raise ValueError('App-like auto width requires explicit system_density')
    if type(system_density) not in (int, float):
        raise TypeError('system_density must be an explicit Java float')
    numerator = _知乎_content__reader_float32(float(0 if width_pixels is None else width_pixels))
    try:
        denominator = _知乎_content__reader_float32(float(system_density))
    except OverflowError:
        denominator = _知乎_content_math.inf if system_density > 0 else -_知乎_content_math.inf
    if denominator == 0:
        quotient = _知乎_content_math.nan if numerator == 0 else _知乎_content_math.copysign(_知乎_content_math.inf, _知乎_content_math.copysign(1.0, numerator) * _知乎_content_math.copysign(1.0, denominator))
    else:
        quotient = _知乎_content__reader_float32(numerator / denominator)
    rounded = _知乎_content__reader_float32(float(round(quotient))) if _知乎_content_math.isfinite(quotient) else quotient
    if _知乎_content_math.isnan(rounded):
        return 0
    if rounded >= (1 << 31) - 1:
        return (1 << 31) - 1
    if rounded <= -(1 << 31):
        return -(1 << 31)
    return int(rounded)
_知乎_content_resolve_reader_window_width = resolve_reader_window_width
del resolve_reader_window_width

def _new_trans_key() -> str:
    return ''.join((_知乎_content_secrets.choice(_知乎_content__TRANS_KEY_ALPHABET) for _ in range(16)))
_知乎_content__new_trans_key = _new_trans_key
del _new_trans_key

def _encrypt_trans_key(value: str) -> str:
    """Match the reference Android RSA alias (BC provider, NoPadding)."""
    message = value.encode('utf-8')
    size = (_知乎_content__MANUSCRIPT_RSA_MODULUS.bit_length() + 7) // 8
    number = int.from_bytes(message, 'big')
    if len(message) > size or number >= _知乎_content__MANUSCRIPT_RSA_MODULUS:
        raise ValueError('trans_key is too long for the official RSA key')
    encrypted = pow(number, _知乎_content__MANUSCRIPT_RSA_EXPONENT, _知乎_content__MANUSCRIPT_RSA_MODULUS)
    return _知乎_content_base64.b64encode(encrypted.to_bytes(size, 'big')).decode('ascii')
_知乎_content__encrypt_trans_key = _encrypt_trans_key
del _encrypt_trans_key

def _quote_reader_json_string(value: str) -> bytes:
    """Write a Java String with the reference Jackson UTF-8 writer's escapes."""
    short_escapes = {'"': '\\"', '\\': '\\\\', '\x08': '\\b', '\t': '\\t', '\n': '\\n', '\x0c': '\\f', '\r': '\\r'}
    parts = ['"']
    for char in value:
        escaped = short_escapes.get(char)
        if escaped is not None:
            parts.append(escaped)
            continue
        code = ord(char)
        if code < 32 or 55296 <= code <= 57343:
            parts.append(f'\\u{code:04X}')
        elif code > 65535:
            scalar = code - 65536
            parts.append(f'\\u{55296 + (scalar >> 10):04X}\\u{56320 + (scalar & 1023):04X}')
        else:
            parts.append(char)
    parts.append('"')
    return ''.join(parts).encode('utf-8')
_知乎_content__quote_reader_json_string = _quote_reader_json_string
del _quote_reader_json_string


def serialize_reader_request_body(trans_key: str | None, window_width: int | None) -> bytes:
    """Serialize nullable Reader DTO fields with the original UTF-8 Jackson rules.

    This is the Java String/Integer model boundary. Production request builders
    resolve window_width before calling it; None here represents a model null.
    The field names and order are those observed from the original Reader DTO.
    """
    if trans_key is not None and (not isinstance(trans_key, str)):
        raise TypeError('trans_key must be a Java String or None')
    if window_width is not None:
        if type(window_width) is not int:
            raise TypeError('window_width must be a Java int or None')
        if not -(1 << 31) <= window_width < 1 << 31:
            raise ValueError('window_width is outside the Java int range')
    encoded_key = b'null' if trans_key is None else _知乎_content__quote_reader_json_string(trans_key)
    encoded_width = b'null' if window_width is None else str(window_width).encode('ascii')
    return b'{"trans_key":' + encoded_key + b',"window_width":' + encoded_width + b'}'
_知乎_content_serialize_reader_request_body = serialize_reader_request_body
del serialize_reader_request_body

def _official_content_request(window_width: int=_知乎_content_PUBLIC_REFERENCE_WINDOW_WIDTH) -> tuple[bytes, str]:
    window_width = _知乎_content_resolve_reader_window_width(window_width)
    trans_key = _知乎_content__new_trans_key()
    body = _知乎_content_serialize_reader_request_body(_知乎_content__encrypt_trans_key(trans_key), window_width)
    return (body, trans_key)
_知乎_content__official_content_request = _official_content_request
del _official_content_request

def _reader_query_is_blank(value: str) -> bool:
    return all((9 <= ord(char) <= 13 or 28 <= ord(char) <= 32 or ord(char) in (160, 5760, 8232, 8233, 8239, 8287, 12288) or (8192 <= ord(char) <= 8202) for char in value))
_知乎_content__reader_query_is_blank = _reader_query_is_blank
del _reader_query_is_blank

class ReaderArgumentsRequiredError(RuntimeError):
    """The initial lazy track_id read requires explicit Fragment arguments."""
_知乎_content_ReaderArgumentsRequiredError = ReaderArgumentsRequiredError
del ReaderArgumentsRequiredError
_知乎_content__READER_TRACK_ID_UNINITIALIZED = object()

class ReaderQueryContext:
    """Original lazy track_id and live koc_title rules for unpacked arguments.

    The mapping is an explicit, already unpacked Bundle input. Android parcel
    loading and type-warning side effects are outside this String-value model.
    Construction keeps its reference without reading or enumerating entries.
    """

    def __init__(self, arguments: _知乎_content_Mapping[str, object] | None=None):
        self.arguments = arguments
        self._track_id = _知乎_content__READER_TRACK_ID_UNINITIALIZED
        self._track_id_lock = _知乎_content_threading.RLock()

    def _resolved_track_id(self) -> str:
        track_id = self._track_id
        if track_id is _知乎_content__READER_TRACK_ID_UNINITIALIZED:
            with self._track_id_lock:
                track_id = self._track_id
                if track_id is _知乎_content__READER_TRACK_ID_UNINITIALIZED:
                    arguments = self.arguments
                    if arguments is None:
                        raise _知乎_content_ReaderArgumentsRequiredError('Fragment arguments are required to resolve track_id')
                    if not isinstance(arguments, _知乎_content_Mapping):
                        raise TypeError('arguments must be an explicit unpacked mapping or None')
                    value = arguments.get('track_id', '')
                    track_id = value if isinstance(value, str) else ''
                    self._track_id = track_id
        return track_id

    def extra_query_for(self, section_id: str) -> dict[str, str]:
        if not isinstance(section_id, str):
            raise TypeError('section_id must be a Java String')
        track_id = self._resolved_track_id()
        if section_id.encode('utf-16-le', 'surrogatepass') != track_id.encode('utf-16-le', 'surrogatepass'):
            return {}
        arguments = self.arguments
        if arguments is None:
            return {}
        if not isinstance(arguments, _知乎_content_Mapping):
            raise TypeError('arguments must be an explicit unpacked mapping or None')
        value = arguments.get('koc_title')
        if not isinstance(value, str) or _知乎_content__reader_query_is_blank(value):
            return {}
        return {'koc_title': value}
_知乎_content_ReaderQueryContext = ReaderQueryContext
del ReaderQueryContext

def filter_reader_extra_query(extra_query: _知乎_content_Mapping[str, str] | None=None) -> dict[str, str]:
    """Copy explicit normal-Reader query inputs using the original ne filters."""
    if extra_query is None:
        return {}
    if not isinstance(extra_query, _知乎_content_Mapping):
        raise TypeError('extra_query must be a mapping of Java Strings or None')
    selected = {}
    for name in extra_query:
        if not isinstance(name, str):
            raise TypeError('extra_query keys must be Java Strings')
        if name != 'is_mid_long':
            selected[name] = extra_query[name]
    result = {}
    for name, value in selected.items():
        if not isinstance(value, str):
            raise TypeError('extra_query values must be Java Strings')
        if not _知乎_content__reader_query_is_blank(value):
            result[name] = value
    return result
_知乎_content_filter_reader_extra_query = filter_reader_extra_query
del filter_reader_extra_query

def _encode_reader_query_component(value: str) -> str:
    text = value.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
    safe = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._*'
    return ''.join((chr(byte) if byte in safe else f'%{byte:02X}' for byte in text.encode('utf-8', 'replace')))
_知乎_content__encode_reader_query_component = _encode_reader_query_component
del _encode_reader_query_component

def build_reader_content_url(bookid: str, section_id: str, window_width: int, *, extra_query: _知乎_content_Mapping[str, str] | None=None) -> str:
    """Build the Reader URL with its fixed query followed by explicit extras."""
    extra = _知乎_content_filter_reader_extra_query(extra_query)
    if not all((isinstance(identifier, str) and _知乎_content_re.fullmatch('[0-9]{1,32}', identifier) for identifier in (bookid, section_id))):
        raise _知乎_content_StoryContentError('invalid_id', '书籍或章节 ID 格式不正确')
    resolved_width = _知乎_content_resolve_reader_window_width(window_width)
    url = f'https://api.zhihu.com/remix-pre-web/manuscript/{bookid}/{section_id}/content?window_width={resolved_width}'
    for name, value in extra.items():
        url += '&' + _知乎_content__encode_reader_query_component(name) + '=' + _知乎_content__encode_reader_query_component(value)
    return url
_知乎_content_build_reader_content_url = build_reader_content_url
del build_reader_content_url

def restore_font_text(text: str, font: dict) -> str:
    """Reject the legacy web-font route; Reader decoding uses its own crypto."""
    raise _知乎_content_StoryContentError('content_decode_unavailable', '网页字体还原已禁用；请使用官方 Reader 正文解密接口', 200)
_知乎_content_restore_font_text = restore_font_text
del restore_font_text

class _ReaderText(_知乎_content_HTMLParser):
    _blocks = {'p', 'div', 'li', 'blockquote', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
    _skip = {'script', 'style', 'template', 'iframe', 'noscript'}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._omitted: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._skip:
            self._omitted.append(tag)
        elif not self._omitted:
            if tag == 'br':
                self.parts.append('\n')
            elif tag in self._blocks:
                self.parts.append('\n\n')

    def handle_endtag(self, tag):
        if self._omitted:
            if tag == self._omitted[-1]:
                self._omitted.pop()
        elif tag in self._blocks:
            self.parts.append('\n\n')

    def handle_data(self, data):
        if not self._omitted:
            self.parts.append(_知乎_content_re.sub('[ \\t\\r\\n]+', ' ', data))

    def text(self) -> str:
        text = _知乎_content_re.sub('[ \\t]+(?=\\n)|(?<=\\n)[ \\t]+', '', ''.join(self.parts))
        return _知乎_content_re.sub('\\n{3,}', '\n\n', text).strip()
_知乎_content__ReaderText = _ReaderText
del _ReaderText

def _read_json(transport, url: str, data: bytes, timeout: float, limit: int) -> dict:
    try:
        status, raw = transport(url, data, {'Accept': 'application/json', 'Content-Type': 'application/json; charset=UTF-8'}, timeout)
    except Exception as exc:
        status = getattr(exc, 'http_status', None)
        if status is not None:
            raise _知乎_content_StoryContentError('response_too_large', '正文响应超出大小限制', status) from None
        raise _知乎_content_StoryContentError('network_error', '无法连接知乎正文接口') from None
    return _知乎_content_parse_content_response(status, raw, limit)

def _parse_content_response(status, raw, limit):
    if status != 200:
        reason = 'access_denied' if status in (401, 403, 451) else 'http_error'
        detail = '知乎拒绝了匿名正文请求' if reason == 'access_denied' else f'知乎正文接口返回 HTTP {status}'
        raise _知乎_content_StoryContentError(reason, detail, status)
    if not isinstance(raw, (str, bytes)):
        raise _知乎_content_StoryContentError('invalid_response', '知乎正文接口返回了无效数据', status)
    try:
        raw_size = len(raw.encode('utf-8')) if isinstance(raw, str) else len(raw)
    except UnicodeError:
        raise _知乎_content_StoryContentError('invalid_response', '知乎正文接口返回了无效编码', status) from None
    if raw_size > limit:
        raise _知乎_content_StoryContentError('response_too_large', '正文响应超出大小限制', status)
    try:
        result = _知乎_content_json.loads(raw.decode('utf-8', 'strict') if isinstance(raw, bytes) else raw)
    except (ValueError, UnicodeError, RecursionError):
        result = None
    if not isinstance(result, dict):
        raise _知乎_content_StoryContentError('invalid_response', '知乎正文接口返回了无效 JSON', status)
    if result.get('error'):
        raise _知乎_content_StoryContentError('access_denied', '知乎未开放本次匿名正文请求', status)
    return result
_知乎_content_parse_content_response = _parse_content_response
del _parse_content_response

_知乎_content__read_json = _read_json
del _read_json

def _prepare_content_request( bookid: str, section_id: str, *, window_width: int | None=_知乎_content_PUBLIC_REFERENCE_WINDOW_WIDTH, width_pixels: int | None=None, system_density: float | None=None, extra_query: _知乎_content_Mapping[str, str] | None=None, reader_context: _知乎_content_ReaderQueryContext | None=None):
    if reader_context is not None and extra_query is not None:
        raise ValueError('reader_context and extra_query cannot both be supplied')
    if reader_context is not None and (not isinstance(reader_context, _知乎_content_ReaderQueryContext)):
        raise TypeError('reader_context must be ReaderQueryContext or None')
    if not all((isinstance(identifier, str) and _知乎_content_re.fullmatch('[0-9]{1,32}', identifier) for identifier in (bookid, section_id))):
        raise _知乎_content_StoryContentError('invalid_id', '书籍或章节 ID 格式不正确')
    resolved_width = _知乎_content_resolve_reader_window_width(window_width, width_pixels=width_pixels, system_density=system_density)
    extra = reader_context.extra_query_for(section_id) if reader_context is not None else extra_query
    url = _知乎_content_build_reader_content_url(bookid, section_id, resolved_width, extra_query=extra)
    body, trans_key = _知乎_content__official_content_request(resolved_width)
    return url, body, trans_key
_知乎_content_prepare_content_request = _prepare_content_request
del _prepare_content_request

def _decode_content_response(response, bookid, section_id, trans_key):
    manuscript = response.get('manuscript_sum')
    manuscript = manuscript if isinstance(manuscript, dict) else {}
    info = manuscript.get('manuscript_info')
    if not isinstance(info, dict):
        raise _知乎_content_StoryContentError('invalid_response', '知乎未返回章节元数据', 200)
    title = info.get('title')
    returned_id = info.get('id')
    if type(returned_id) not in (str, int) or str(returned_id) != section_id or (not isinstance(title, str)) or (not title.strip()):
        raise _知乎_content_StoryContentError('invalid_response', '知乎返回的章节信息无效', 200)
    parent = info.get('parent')
    parent_id = parent.get('id') if isinstance(parent, dict) else None
    if type(parent_id) not in (str, int) or str(parent_id) != bookid:
        raise _知乎_content_StoryContentError('invalid_response', '知乎返回的章节所属书籍不匹配', 200)
    authors = info.get('authors')
    names = tuple((author['name'].strip() for author in authors if isinstance(author, dict) and isinstance(author.get('name'), str) and author['name'].strip())) if isinstance(authors, list) else ()
    finished = info.get('is_finished')
    finished = finished if type(finished) is bool else None
    word_count_text = info.get('word_count_text')
    word_count_text = word_count_text if isinstance(word_count_text, str) and len(word_count_text) <= 64 else ''
    manuscript_content = manuscript.get('manuscript_content')
    content_data = manuscript_content.get('data') if isinstance(manuscript_content, dict) else None
    if not isinstance(content_data, dict) or not isinstance(content_data.get('script'), str):
        raise _知乎_content_StoryContentError('invalid_response', '知乎未返回可识别的正文数据', 200)
    script_type = content_data.get('script_type')
    if isinstance(script_type, bool) or not isinstance(script_type, int):
        raise _知乎_content_StoryContentError('invalid_response', '知乎返回的正文类型无效', 200)
    if script_type == 1:
        ReaderDecodeError = _知乎_reader_crypto_ReaderDecodeError
        decode_script = _知乎_reader_crypto_decode_script
        code = response.get('code')
        if not isinstance(code, dict):
            raise _知乎_content_StoryContentError('invalid_response', '知乎未返回 Reader 解码元信息', 200)
        try:
            script_text = decode_script(content_data['script'], code.get('article_code'), code.get('log'), trans_key)
        except (ReaderDecodeError, TypeError, UnicodeError):
            raise _知乎_content_StoryContentError('content_decode_failed', 'Reader 正文载荷未通过解码校验', 200) from None
    elif script_type == 0:
        try:
            script_text = _知乎_content_base64.b64decode(content_data['script'], validate=True).decode('utf-8')
        except (ValueError, UnicodeDecodeError):
            raise _知乎_content_StoryContentError('invalid_response', '知乎返回的文本正文编码无效', 200) from None
    else:
        raise _知乎_content_StoryContentError('content_decode_unavailable', f'暂不支持知乎正文类型 script_type={script_type}', 200)
    parser = _知乎_content__ReaderText()
    parser.feed(script_text)
    parser.close()
    text = parser.text()
    if not text:
        raise _知乎_content_StoryContentError('content_unavailable', '此章节没有可直接读取的公开正文', 200)
    evidence = []
    if info.get('is_free') is False:
        evidence.append('is_free_false')
    elif info.get('is_free') is not True:
        evidence.append('is_free_unknown')
    if bool(info.get('truncate_jump_url')):
        evidence.append('truncate_jump_url_present')
    is_preview = info.get('is_free') is not True or bool(info.get('truncate_jump_url'))
    return _知乎_content_StoryContent(
        bookid, section_id, title.strip(), names, text, is_preview, tuple(evidence), 'unknown',
        is_finished=finished, word_count_text=word_count_text,
    )
_知乎_content_decode_content_response = _decode_content_response
del _decode_content_response

def read_public_content(transport, bookid: str, section_id: str, timeout: float, limit: int, *, window_width: int | None=_知乎_content_PUBLIC_REFERENCE_WINDOW_WIDTH, width_pixels: int | None=None, system_density: float | None=None, extra_query: _知乎_content_Mapping[str, str] | None=None, reader_context: _知乎_content_ReaderQueryContext | None=None) -> _知乎_content_StoryContent:
    url, body, trans_key = _知乎_content_prepare_content_request(bookid, section_id, window_width=window_width, width_pixels=width_pixels, system_density=system_density, extra_query=extra_query, reader_context=reader_context)
    response = _知乎_content__read_json(transport, url, body, timeout, limit)
    return _知乎_content_decode_content_response(response, bookid, section_id, trans_key)
_知乎_content_read_public_content = read_public_content
del read_public_content

# ===== 知乎协议：catalog =====

"""Read a Reader chapter catalog using a caller-supplied signed transport.

``complete`` describes catalog enumeration and metadata consistency. It does not
establish that chapter bodies are available or that returned bodies are complete.
This module does not initialize sessions, read credentials, or download bodies.
"""
from dataclasses import dataclass as _知乎_catalog_dataclass, replace as _知乎_catalog_replace
import json as _知乎_catalog_json
import math as _知乎_catalog_math
import re as _知乎_catalog_re
from typing import Callable as _知乎_catalog_Callable
from urllib.parse import parse_qsl as _知乎_catalog_parse_qsl, urlencode as _知乎_catalog_urlencode, urljoin as _知乎_catalog_urljoin, urlsplit as _知乎_catalog_urlsplit
_知乎_catalog__ORIGIN = 'https://api.zhihu.com'
_知乎_catalog__IDENTIFIER = _知乎_catalog_re.compile('[0-9]{1,32}\\Z')
_知乎_catalog_Transport = _知乎_catalog_Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]

@_知乎_catalog_dataclass(frozen=True)
class CatalogChapter:
    bookid: str
    section_id: str
    title: str
    index: int | None
    is_lock: bool | None
    word_count: int | None = None
    word_count_text: str = ''
    serial_number_text: str = ''
    has_work_group: bool = False
_知乎_catalog_CatalogChapter = CatalogChapter
del CatalogChapter

@_知乎_catalog_dataclass(frozen=True)
class CatalogPage:
    url: str
    http_status: int | None
    row_count: int = 0
    chapter_count: int = 0
    reported_total: int | None = None
    is_end: bool | None = None
_知乎_catalog_CatalogPage = CatalogPage
del CatalogPage

@_知乎_catalog_dataclass(frozen=True)
class StoryCatalog:
    bookid: str
    chapters: tuple[_知乎_catalog_CatalogChapter, ...]
    reported_total: int | None
    pages: tuple[_知乎_catalog_CatalogPage, ...]
    complete: bool
    reasons: tuple[str, ...]
    is_long: bool | None = None
    title: str = ''
_知乎_catalog_StoryCatalog = StoryCatalog
del StoryCatalog

class StoryCatalogError(RuntimeError):

    def __init__(self, reason: str, detail: str, http_status: int | None=None):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail
        self.http_status = http_status
_知乎_catalog_StoryCatalogError = StoryCatalogError
del StoryCatalogError

def _issue(reason: str, status: int | None=None) -> _知乎_catalog_StoryCatalogError:
    return _知乎_catalog_StoryCatalogError(reason, 'Reader catalog could not be verified', status)
_知乎_catalog__issue = _issue
del _issue

def _checked_url(value: str, bookid: str) -> str:
    if not isinstance(value, str) or not value or any((ord(c) <= 32 or ord(c) == 127 for c in value)):
        raise _知乎_catalog__issue('catalog_next_outside_book')
    try:
        url = _知乎_catalog_urljoin(_知乎_catalog__ORIGIN + '/', value)
        parsed = _知乎_catalog_urlsplit(url)
    except ValueError:
        raise _知乎_catalog__issue('catalog_next_outside_book') from None
    allowed = {'/km-indep-home-comm/catalog/' + bookid, '/km-indep-home/catalog/' + bookid + '/v2'}
    if parsed.scheme != 'https' or parsed.netloc != 'api.zhihu.com' or parsed.path not in allowed or parsed.fragment:
        raise _知乎_catalog__issue('catalog_next_outside_book')
    return url
_知乎_catalog__checked_url = _checked_url
del _checked_url

def _page_url(url: str) -> str:
    parsed = _知乎_catalog_urlsplit(url)
    paging_fields = {'after_id', 'before_id', 'include_search_id', 'need_boundary', 'limit', 'offset'}
    query = _知乎_catalog_urlencode([(key, value) for key, value in _知乎_catalog_parse_qsl(parsed.query, keep_blank_values=True) if key in paging_fields])
    return _知乎_catalog__ORIGIN + parsed.path + ('?' + query if query else '')
_知乎_catalog__page_url = _page_url
del _page_url

def _chapter(item: dict, bookid: str) -> _知乎_catalog_CatalogChapter:
    section = item['section_id']
    business = item.get('business_id')
    if business is None:
        business = bookid
    if isinstance(section, bool) or not isinstance(section, (str, int)) or (not _知乎_catalog__IDENTIFIER.fullmatch(str(section))) or int(section) <= 0 or isinstance(business, bool) or (not isinstance(business, (str, int))) or (str(business) != bookid):
        raise _知乎_catalog__issue('catalog_identity_mismatch')
    title, index, locked = (item.get('title', ''), item.get('idx'), item.get('is_lock'))
    if not isinstance(title, str) or (index is not None and (isinstance(index, bool) or not isinstance(index, int))) or (locked is not None and (not isinstance(locked, bool))):
        raise _知乎_catalog__issue('catalog_invalid_row')
    count = item.get('word_count')
    count = count if type(count) is int and count > 0 else None
    text = item.get('word_count_text')
    text = text if type(text) is str and len(text) <= 64 else ''
    serial = item.get('serial_number_text')
    serial = serial if type(serial) is str and len(serial) <= 64 else ''
    return _知乎_catalog_CatalogChapter(
        bookid, str(section), title, index, locked, count, text, serial,
        item.get('work_info') not in (None, {}, ''))
_知乎_catalog__chapter = _chapter
del _chapter

def read_catalog(transport: _知乎_catalog_Transport, bookid: str, timeout: float, limit: int, *, max_pages: int=100) -> _知乎_catalog_StoryCatalog:
    """Return verified catalog metadata, retaining partial results on rejection.

    ``limit`` is the maximum UTF-8 response size in bytes per request. The Reader
    route uses pages of 20 rows. Invalid caller parameters raise ``ValueError``;
    transport, server, and pagination failures are recorded in ``reasons``.
    Unknown rows are recorded rather than silently allowing a complete result.
    """
    if not callable(transport):
        raise ValueError('transport must be callable')
    if not isinstance(bookid, str) or not _知乎_catalog__IDENTIFIER.fullmatch(bookid):
        raise ValueError('bookid must contain 1..32 ASCII decimal digits')
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (not 0 < timeout <= 300) or (not _知乎_catalog_math.isfinite(timeout)):
        raise ValueError('timeout must be finite and greater than 0, at most 300')
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError('limit must be a positive response byte limit')
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
        raise ValueError('max_pages must be a positive integer')
    url = _知乎_catalog__ORIGIN + '/km-indep-home-comm/catalog/' + bookid + '?' + _知乎_catalog_urlencode({'include_search_id': 0, 'need_boundary': 1, 'limit': 20, 'scene': 'manuscript'})
    chapters: list[_知乎_catalog_CatalogChapter] = []
    pages: list[_知乎_catalog_CatalogPage] = []
    reasons: list[str] = []
    seen_urls: set[str] = set()
    seen_pages: set[tuple[str, ...]] = set()
    seen_chapters: dict[str, _知乎_catalog_CatalogChapter] = {}
    total: int | None = None
    catalog_is_long: bool | None = None
    catalog_title = ''
    reached_end = False
    for page_number in range(max_pages):
        try:
            url = _知乎_catalog__checked_url(url, bookid)
            if url in seen_urls:
                raise _知乎_catalog__issue('catalog_repeated_url')
            seen_urls.add(url)
            try:
                status, raw = transport(url, None, {'Accept': 'application/json'}, timeout)
            except Exception as error:
                status = getattr(error, 'http_status', None)
                status = status if isinstance(status, int) and (not isinstance(status, bool)) else None
                pages.append(_知乎_catalog_CatalogPage(_知乎_catalog__page_url(url), status))
                reason = 'catalog_response_too_large' if type(error).__name__ == '_ResponseTooLarge' else 'catalog_transport_error'
                raise _知乎_catalog__issue(reason, status) from None
            observed_status = status if isinstance(status, int) and (not isinstance(status, bool)) else None
            pages.append(_知乎_catalog_CatalogPage(_知乎_catalog__page_url(url), observed_status))
            if observed_status is None:
                raise _知乎_catalog__issue('catalog_invalid_response')
            if status != 200:
                raise _知乎_catalog__issue('catalog_rejected', status)
            if not isinstance(raw, (str, bytes)):
                raise _知乎_catalog__issue('catalog_invalid_response', status)
            try:
                size = len(raw.encode('utf-8')) if isinstance(raw, str) else len(raw)
            except UnicodeError:
                raise _知乎_catalog__issue('catalog_invalid_response', status) from None
            if size > limit:
                raise _知乎_catalog__issue('catalog_response_too_large', status)
            try:
                payload = _知乎_catalog_json.loads(raw.decode('utf-8', 'strict') if isinstance(raw, bytes) else raw)
            except (ValueError, UnicodeError, RecursionError):
                raise _知乎_catalog__issue('catalog_invalid_response', status) from None
            if not isinstance(payload, dict):
                raise _知乎_catalog__issue('catalog_invalid_response', status)
            if payload.get('error') is not None:
                raise _知乎_catalog__issue('catalog_rejected', status)
            parent = payload.get('parent')
            if isinstance(parent, dict):
                parent_long = parent.get('is_long')
                parent_title = parent.get('title')
                if page_number == 0:
                    catalog_is_long = parent_long if type(parent_long) is bool else None
                    catalog_title = parent_title.strip() if type(parent_title) is str and len(parent_title) <= 500 else ''
                elif ((catalog_is_long is not None and parent_long is not catalog_is_long)
                      or (catalog_title and parent_title != catalog_title)):
                    raise _知乎_catalog__issue('catalog_parent_changed', status)
            data = payload.get('data')
            if not isinstance(data, list):
                raise _知乎_catalog__issue('catalog_invalid_response', status)
            pages[-1] = _知乎_catalog_replace(pages[-1], row_count=len(data))
            paging = payload.get('paging')
            if not isinstance(paging, dict):
                raise _知乎_catalog__issue('catalog_missing_paging', status)
            reported = paging.get('total')
            if isinstance(reported, bool) or not isinstance(reported, int) or reported < 0:
                raise _知乎_catalog__issue('catalog_missing_total', status)
            is_end = paging.get('is_end')
            pages[-1] = _知乎_catalog_replace(pages[-1], reported_total=reported, is_end=is_end if isinstance(is_end, bool) else None)
            if total is not None and total != reported:
                raise _知乎_catalog__issue('catalog_total_changed', status)
            total = reported
            if not isinstance(is_end, bool):
                raise _知乎_catalog__issue('catalog_invalid_is_end', status)
            if 'is_first' in paging and (not isinstance(paging['is_first'], bool)):
                raise _知乎_catalog__issue('catalog_invalid_is_first', status)
            if page_number == 0 and paging.get('is_first') is False:
                reasons.append('catalog_not_first_page')
            current: dict[str, _知乎_catalog_CatalogChapter] = {}
            page_ids = []
            for row_number, item in enumerate(data):
                # App 首屏的“详情”导航不是章节；只排除已核实的完整固定结构。
                if (page_number == 0 and row_number == 0 and isinstance(item, dict)
                        and type(item.get('template_type')) is int and item['template_type'] == 0
                        and item.get('section_id') == '0'
                        and item.get('business_id') == bookid
                        and item.get('business_type') == ''
                        and item.get('title') == '详情'
                        and type(item.get('idx')) is int and item['idx'] == 0
                        and type(item.get('global_idx')) is int and item['global_idx'] == 0
                        and item.get('serial_number_text') == ''
                        and type(item.get('word_count')) is int and item['word_count'] == 0
                        and item.get('word_count_text') == ''
                        and item.get('work_info') is None):
                    continue
                if not isinstance(item, dict) or item.get('section_id') is None:
                    reasons.append('catalog_unknown_row')
                    continue
                chapter = _知乎_catalog__chapter(item, bookid)
                page_ids.append(chapter.section_id)
                previous = current.get(chapter.section_id) or seen_chapters.get(chapter.section_id)
                if previous is not None and previous != chapter:
                    raise _知乎_catalog__issue('catalog_conflicting_chapter', status)
                if chapter.section_id in current:
                    reasons.append('catalog_duplicate_chapter')
                current[chapter.section_id] = chapter
            signature = tuple(page_ids)
            if signature and signature in seen_pages:
                raise _知乎_catalog__issue('catalog_repeated_page', status)
            seen_pages.add(signature)
            added = 0
            for chapter in current.values():
                if chapter.section_id not in seen_chapters:
                    seen_chapters[chapter.section_id] = chapter
                    chapters.append(chapter)
                    added += 1
            pages[-1] = _知乎_catalog_replace(pages[-1], chapter_count=added)
            if is_end:
                reached_end = True
                break
            if not current:
                raise _知乎_catalog__issue('catalog_empty_page', status)
            next_url = paging.get('next')
            if not isinstance(next_url, str) or not next_url:
                raise _知乎_catalog__issue('catalog_missing_next', status)
            url = _知乎_catalog__checked_url(next_url, bookid)
        except _知乎_catalog_StoryCatalogError as error:
            reasons.append(error.reason)
            break
    else:
        reasons.append('catalog_page_limit')
    if total is not None and len(chapters) != total:
        reasons.append('catalog_total_mismatch')
    if not chapters:
        reasons.append('catalog_empty')
    unique_reasons = tuple(dict.fromkeys(reasons))
    return _知乎_catalog_StoryCatalog(
        bookid, tuple(chapters), total, tuple(pages),
        reached_end and bool(chapters) and (not unique_reasons), unique_reasons,
        catalog_is_long, catalog_title)
_知乎_catalog_read_catalog = read_catalog
del read_catalog

# ===== 知乎协议：http_session =====

"""In-memory HTTP cookies and a persistent, bounded urllib transport.

The default bridge behavior replaces a supplied Cookie header only when the
jar has matching cookies. ``prefer_explicit=True`` instead preserves an
explicit caller Cookie. Cookie is applied at the HTTP bridge, which callers
must use only after checking that their signature excludes that header.

The jar follows standard-library domain/path/secure/expiry policy. This does
not claim identical cookie ordering or device identity to the Android App.
No cookie file, environment proxy, retry, or identity refresh is used.
"""
from collections.abc import Mapping as _知乎_http_session_Mapping
from email.message import Message as _知乎_http_session_Message
import http.cookiejar as _知乎_导入子模块
import http as _知乎_http_session_http
del _知乎_导入子模块
import ipaddress as _知乎_http_session_ipaddress
import socket as _知乎_导入子模块
import socket as _知乎_http_session_socket
del _知乎_导入子模块
from http.cookies import CookieError as _知乎_http_session_CookieError, SimpleCookie as _知乎_http_session_SimpleCookie
import threading as _知乎_http_session_threading
import time as _知乎_http_session_time
import urllib.error as _知乎_导入子模块
import urllib as _知乎_http_session_urllib
del _知乎_导入子模块
import urllib.parse as _知乎_导入子模块
import urllib as _知乎_http_session_urllib
del _知乎_导入子模块
import urllib.request as _知乎_导入子模块
import urllib as _知乎_http_session_urllib
del _知乎_导入子模块
_知乎_http_session_MAX_RESPONSE_BYTES = 1024 * 1024

class _ResponseTooLarge(ValueError):

    def __init__(self, message='response exceeds byte limit', *, http_status=None):
        super().__init__(message)
        self.http_status = http_status
_知乎_http_session__ResponseTooLarge = _ResponseTooLarge
del _ResponseTooLarge
_知乎_http_session_ResponseTooLarge = _知乎_http_session__ResponseTooLarge

def _cookie_names(values):
    names = set()
    for value in values:
        parsed = _知乎_http_session_SimpleCookie()
        try:
            parsed.load(value)
        except _知乎_http_session_CookieError:
            continue
        names.update(parsed)
    return tuple(sorted(names))
_知乎_http_session__cookie_names = _cookie_names
del _cookie_names

def _response_headers(response):
    info = getattr(response, 'info', None)
    headers = info() if callable(info) else None
    if headers is None:
        headers = getattr(response, 'headers', None)
    if hasattr(headers, 'get_all'):
        return headers
    normalized = _知乎_http_session_Message()
    if isinstance(headers, _知乎_http_session_Mapping):
        for name, value in headers.items():
            values = value if isinstance(value, (list, tuple)) else (value,)
            for item in values:
                normalized.add_header(name, str(item))
    return normalized
_知乎_http_session__response_headers = _response_headers
del _response_headers

class _CookieResponse:

    def __init__(self, headers):
        self._headers = headers

    def info(self):
        return self._headers
_知乎_http_session__CookieResponse = _CookieResponse
del _CookieResponse

def _normalize_source_ip(source_ip):
    """Validate a specific local IPv4 bind address without reading host state."""
    if source_ip is None:
        return None
    if not isinstance(source_ip, str):
        raise ValueError('source_ip must be an explicit IPv4 address')
    try:
        address = _知乎_http_session_ipaddress.IPv4Address(source_ip)
    except _知乎_http_session_ipaddress.AddressValueError:
        raise ValueError('source_ip must be an explicit IPv4 address') from None
    if str(address) != source_ip or address.is_unspecified or address.is_multicast or address.is_reserved:
        raise ValueError('source_ip must be a specific unicast IPv4 address')
    return str(address)
_知乎_http_session__normalize_source_ip = _normalize_source_ip
del _normalize_source_ip

def _IPv4Connection(http_class, host, **connection_args):
    """Build an HTTP connection that resolves host to IPv4 only.

    The public guest bootstrap is refused with code 40361 when the request
    leaves over IPv6; the same request over IPv4 returns a normal guest token.
    Standard getaddrinfo returns AAAA before A, so the App's own IPv4 path is
    pinned here instead of relying on resolver ordering.
    """
    connection = http_class(host, **connection_args)
    hostname, port = connection.host, connection.port
    resolver = _知乎_http_session_socket.getaddrinfo

    def ipv4_only(target_host, target_port, family=0, type=0, proto=0, flags=0):
        results = resolver(target_host, target_port, _知乎_http_session_socket.AF_INET, type, proto, flags)
        return [item for item in results if item[0] == _知乎_http_session_socket.AF_INET]
    original = connection._create_connection

    def create_connection(address, timeout=None, source_address=None, *args, **kwargs):
        saved = _知乎_http_session_socket.getaddrinfo
        _知乎_http_session_socket.getaddrinfo = ipv4_only
        try:
            return original(address, timeout=timeout, source_address=source_address, *args, **kwargs)
        finally:
            _知乎_http_session_socket.getaddrinfo = saved
    connection._create_connection = create_connection
    return connection
_知乎_http_session__IPv4Connection = _IPv4Connection
del _IPv4Connection

class _SourceIPHandlerMixin:

    def __init__(self, source_address, *args, **kwargs):
        self._source_address = source_address
        super().__init__(*args, **kwargs)

    def do_open(self, http_class, request, **http_conn_args):

        def bound_connection(host, **connection_args):
            connection_args['source_address'] = self._source_address
            connection = _知乎_http_session__IPv4Connection(http_class, host, **connection_args)
            extras = getattr(request, '_extra_header_fields', ())
            ordered = getattr(request, '_ordered_header_fields', None)
            if ordered is not None:
                framing = {'host', 'content-length', 'transfer-encoding', 'connection', 'proxy-connection', 'proxy-authorization'}
                fields = tuple(((name, value) for name, value in ordered if name.lower() not in framing))
                names = {name.lower() for name, value in fields}
                original_putheader = connection.putheader
                original_endheaders = connection.endheaders

                def putheader(name, *values):
                    if name.lower() not in names:
                        original_putheader(name, *values)

                def endheaders(*args, **kwargs):
                    for name, value in fields:
                        original_putheader(name, value)
                    return original_endheaders(*args, **kwargs)
                connection.putheader = putheader
                connection.endheaders = endheaders
            elif extras:
                original_putheader = connection.putheader

                def putheader(name, *values):
                    original_putheader(name, *values)
                    for extra_name, extra_value in extras:
                        if name.lower() == extra_name.lower():
                            original_putheader(extra_name, extra_value)
                connection.putheader = putheader
            return connection
        return super().do_open(bound_connection, request, **http_conn_args)
_知乎_http_session__SourceIPHandlerMixin = _SourceIPHandlerMixin
del _SourceIPHandlerMixin

class _SourceIPHTTPHandler(_知乎_http_session__SourceIPHandlerMixin, _知乎_http_session_urllib.request.HTTPHandler):
    pass
_知乎_http_session__SourceIPHTTPHandler = _SourceIPHTTPHandler
del _SourceIPHTTPHandler

class _SourceIPHTTPSHandler(_知乎_http_session__SourceIPHandlerMixin, _知乎_http_session_urllib.request.HTTPSHandler):
    pass
_知乎_http_session__SourceIPHTTPSHandler = _SourceIPHTTPSHandler
del _SourceIPHTTPSHandler

class _RepeatedHTTPSHandler(_知乎_http_session__SourceIPHTTPSHandler):

    def __init__(self):
        self._source_address = None
        self._context = None
        _知乎_http_session_urllib.request.AbstractHTTPHandler.__init__(self)
_知乎_http_session__RepeatedHTTPSHandler = _RepeatedHTTPSHandler
del _RepeatedHTTPSHandler

class _NoRedirect(_知乎_http_session_urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
_知乎_http_session__NoRedirect = _NoRedirect
del _NoRedirect

class _SecureKeyCookieJar(_知乎_http_session_http.cookiejar.CookieJar):
    """Keep plain/Secure variants distinct without changing Cookie.name.

    The App's stored-cookie key includes Secure. Domain, path, sending policy
    and cookie parsing otherwise remain the standard-library implementation.
    This private jar uses the existing Netscape policy, not RFC2965 storage.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._deleting_secure = None

    def set_cookie(self, cookie):
        with self._cookies_lock:
            cookies = self._cookies.setdefault(cookie.domain, {}).setdefault(cookie.path, {})
            cookies[cookie.name, bool(cookie.secure)] = cookie

    def _cookie_from_cookie_tuple(self, tup, request):
        with self._cookies_lock:
            previous = self._deleting_secure
            self._deleting_secure = bool(tup[2].get('secure', False))
            try:
                return super()._cookie_from_cookie_tuple(tup, request)
            finally:
                self._deleting_secure = previous

    def clear(self, domain=None, path=None, name=None):
        with self._cookies_lock:
            if name is None or domain is None or path is None:
                return super().clear(domain, path, name)
            if self._deleting_secure is not None:
                return super().clear(domain, path, (name, self._deleting_secure))
            cookies = self._cookies[domain][path]
            keys = [(name, secure) for secure in (False, True) if (name, secure) in cookies]
            if not keys:
                raise KeyError(name)
            for key in keys:
                super().clear(domain, path, key)

    def _clear_exact(self, cookie):
        super().clear(cookie.domain, cookie.path, (cookie.name, bool(cookie.secure)))

    def clear_session_cookies(self):
        with self._cookies_lock:
            for cookie in self:
                if cookie.discard:
                    self._clear_exact(cookie)

    def clear_expired_cookies(self):
        with self._cookies_lock:
            now = _知乎_http_session_time.time()
            for cookie in self:
                if cookie.is_expired(now):
                    self._clear_exact(cookie)
_知乎_http_session__SecureKeyCookieJar = _SecureKeyCookieJar
del _SecureKeyCookieJar

class HttpSession:
    """Own one memory-only CookieJar and lazily reuse one HTTP opener."""

    def __init__(self, *, prefer_explicit: bool=False, max_response_bytes: int=_知乎_http_session_MAX_RESPONSE_BYTES, source_ip: str | None=None):
        if not isinstance(prefer_explicit, bool):
            raise TypeError('prefer_explicit must be bool')
        if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int) or (not 1 <= max_response_bytes <= _知乎_http_session_MAX_RESPONSE_BYTES):
            raise ValueError('response limit must be between 1 and 1048576 bytes')
        selected_source = _知乎_http_session__normalize_source_ip(source_ip)
        self._source_address = (selected_source, 0) if selected_source is not None else None
        self.prefer_explicit = prefer_explicit
        self._limit = max_response_bytes
        self._jar = _知乎_http_session__SecureKeyCookieJar(policy=_知乎_http_session_http.cookiejar.DefaultCookiePolicy(strict_ns_domain=_知乎_http_session_http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain, strict_ns_set_path=True))
        self._opener = None
        self._repeated_opener = None
        self._lock = _知乎_http_session_threading.RLock()
        self._request_count = 0
        self._last_http_status = None
        self._last_request_cookie_names = ()
        self._last_response_cookie_names = ()

    def __repr__(self):
        return f'HttpSession(prefer_explicit={self.prefer_explicit})'

    def metadata(self):
        """Return names/counts/status only, without any cookie values."""
        with self._lock:
            return {'request_count': self._request_count, 'last_http_status': self._last_http_status, 'last_request_cookie_names': list(self._last_request_cookie_names), 'last_response_cookie_names': list(self._last_response_cookie_names), 'stored_cookie_count': len(self._jar), 'stored_cookie_names': sorted({cookie.name for cookie in self._jar})}

    def _get_opener(self):
        if self._opener is None:
            handlers = [_知乎_http_session_urllib.request.ProxyHandler({}), _知乎_http_session__NoRedirect()]
            if self._source_address is not None:
                handlers.extend((_知乎_http_session__SourceIPHTTPHandler(self._source_address), _知乎_http_session__SourceIPHTTPSHandler(self._source_address)))
            self._opener = _知乎_http_session_urllib.request.build_opener(*handlers)
        return self._opener

    def _bridge_headers(self, url, headers):
        """Return headers and whether the jar selected the outgoing Cookie."""
        copied = dict(headers)
        explicit = any((name.lower() == 'cookie' for name in copied))
        if self.prefer_explicit and explicit:
            return (copied, False)
        probe = _知乎_http_session_urllib.request.Request(url, headers={name: value for name, value in copied.items() if name.lower() != 'cookie'})
        self._jar.add_cookie_header(probe)
        cookie = probe.get_header('Cookie')
        if cookie:
            copied = {name: value for name, value in copied.items() if name.lower() != 'cookie'}
            copied['Cookie'] = cookie
        return (copied, bool(cookie))

    def _get_repeated_opener(self):
        if self._source_address is not None:
            return self._get_opener()
        if self._repeated_opener is None:
            self._repeated_opener = _知乎_http_session_urllib.request.build_opener(_知乎_http_session_urllib.request.ProxyHandler({}), _知乎_http_session__NoRedirect(), _知乎_http_session__SourceIPHTTPHandler(None), _知乎_http_session__RepeatedHTTPSHandler())
        return self._repeated_opener

    def _read_limited(self, response, headers):
        value = headers.get('Content-Length')
        try:
            declared = int(value) if value is not None else None
        except (TypeError, ValueError):
            declared = None
        if declared is not None and declared > self._limit:
            raise _知乎_http_session__ResponseTooLarge('response exceeds byte limit')
        body = response.read(self._limit + 1)
        if len(body) > self._limit:
            raise _知乎_http_session__ResponseTooLarge('response exceeds byte limit')
        return body

    def _prepare_wire_headers(self, url, headers, *, use_cookies, account_cookies=None):
        extra_fields = getattr(headers, 'extra_header_fields', ())
        _ordered_header_items = _知乎_app_protocol__ordered_header_items
        SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
        ordered = _ordered_header_items(headers)
        header_view = SignedHeaderMap(ordered) if ordered is not None else headers
        with self._lock:
            if use_cookies:
                outgoing, jar_cookie_selected = self._bridge_headers(url, header_view)
                if account_cookies is not None:
                    parsed = _知乎_http_session_urllib.parse.urlsplit(url)
                    if parsed.scheme != 'https' or parsed.hostname != 'api.zhihu.com' or parsed.port not in (None, 443):
                        raise ValueError('account cookies require the API origin')
                    if not isinstance(account_cookies, _知乎_http_session_Mapping) or any((name not in ('q_c0', 'z_c0') or not isinstance(value, str) or (not value) or any((ord(char) < 33 or ord(char) > 126 or char in ';,' for char in value)) for name, value in account_cookies.items())):
                        raise ValueError('invalid account cookies')
                    cookie = next((value for name, value in outgoing.items() if name.lower() == 'cookie'), '')
                    parts = [part.strip() for part in cookie.split(';') if part.strip() and part.partition('=')[0].strip() not in ('q_c0', 'z_c0')]
                    parts.extend((name + '=' + account_cookies[name] for name in ('q_c0', 'z_c0') if name in account_cookies))
                    outgoing = {name: value for name, value in outgoing.items() if name.lower() != 'cookie'}
                    if parts:
                        outgoing['Cookie'] = '; '.join(parts)
                    jar_cookie_selected = True
            else:
                outgoing = {name: value for name, value in header_view.items() if name.lower() != 'cookie'}
                jar_cookie_selected = False
            wire_fields = ordered
            if wire_fields is not None:
                new_cookie = next((value for name, value in outgoing.items() if name.lower() == 'cookie'), None)
                if not use_cookies or jar_cookie_selected:
                    wire_fields = tuple((name, value) for name, value in wire_fields if name.lower() != 'cookie')
                    if use_cookies and new_cookie is not None:
                        wire_fields += (('Cookie', new_cookie),)
            return outgoing, wire_fields, extra_fields


    def prepare_account_wire_headers(self, url, headers, *, account_cookies):
        outgoing, ordered, extras = self._prepare_wire_headers(
            url, headers, use_cookies=True, account_cookies=account_cookies)
        return ordered if ordered is not None else tuple(outgoing.items()) + tuple(extras)

    def accept_async_response(self, url, outgoing, status, fields):
        response_headers = _知乎_http_session_Message()
        for name, value in fields:
            response_headers.add_header(name, value)
        request = _知乎_http_session_urllib.request.Request(url, headers=dict(outgoing))
        with self._lock:
            self._request_count += 1
            self._last_http_status = status
            self._last_request_cookie_names = _知乎_http_session__cookie_names(
                value for name, value in outgoing if name.lower() == 'cookie')
            self._last_response_cookie_names = _知乎_http_session__cookie_names(
                response_headers.get_all('Set-Cookie', []))
            self._jar.extract_cookies(_知乎_http_session__CookieResponse(response_headers), request)

    def _send(self, url, data, headers, timeout, *, use_cookies, method=None, account_cookies=None):
        if method is None:
            method = 'GET' if data is None else 'POST'
        elif not isinstance(method, str):
            raise TypeError('method must be a string')
        elif method not in ('GET', 'POST', 'PUT'):
            raise ValueError('method must be GET, POST or PUT')
        if data is not None and (not isinstance(data, bytes)):
            raise TypeError('request body must be bytes or None')
        if not isinstance(headers, _知乎_http_session_Mapping):
            raise TypeError('headers must be a string mapping')
        with self._lock:
            outgoing, wire_fields, extra_fields = self._prepare_wire_headers(url, headers, use_cookies=use_cookies, account_cookies=account_cookies)
            request_data = data
            if method == 'PUT' and data == b'' and (not any((name.lower() == 'content-type' for name in outgoing))):
                request_data = None
            request = _知乎_http_session_urllib.request.Request(url, data=request_data, headers=outgoing, method=method)
            request._extra_header_fields = extra_fields
            request._ordered_header_fields = wire_fields
            self._request_count += 1
            self._last_http_status = None
            cookie_values = (value for name, value in wire_fields if name.lower() == 'cookie') if wire_fields is not None else (request.get_header('Cookie', ''),)
            self._last_request_cookie_names = _知乎_http_session__cookie_names(cookie_values)
            self._last_response_cookie_names = ()
            try:
                opener = self._get_repeated_opener() if extra_fields or wire_fields is not None else self._get_opener()
                response = opener.open(request, timeout=timeout)
            except _知乎_http_session_urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                response_headers = _知乎_http_session__response_headers(response)
                self._last_http_status = status
                self._last_response_cookie_names = _知乎_http_session__cookie_names(response_headers.get_all('Set-Cookie', []))
                if use_cookies:
                    self._jar.extract_cookies(_知乎_http_session__CookieResponse(response_headers), request)
                try:
                    body = self._read_limited(response, response_headers)
                except _知乎_http_session__ResponseTooLarge as error:
                    error.http_status = status
                    raise
                return (status, body)

    def send(self, url, data, headers, timeout):
        """Four-argument transport; apply and update this session's cookies."""
        return self._send(url, data, headers, timeout, use_cookies=True)
    __call__ = send

    def send_account(self, url, data, headers, timeout, *, account_cookies):
        """Send using q_c0/z_c0 captured together with this request's Bearer."""
        return self._send(url, data, headers, timeout, use_cookies=True, account_cookies=account_cookies)

    def request(self, method, url, data, headers, timeout, *, account_cookies=None):
        """Send an explicit GET, POST or PUT through this same memory session."""
        if not isinstance(method, str):
            raise TypeError('method must be a string')
        return self._send(url, data, headers, timeout, use_cookies=True, method=method, account_cookies=account_cookies)

    def replace_account_cookies(self, values):
        """Replace server token q_c0/z_c0 without retaining a previous account.

        JSON Token.cookie has no domain/path attributes. This client uses secure
        api.zhihu.com cookies at / as an explicit local transport policy; it
        does not infer Android's original CookieJar attributes from that JSON.
        Other cookies and ordinary Set-Cookie processing remain in this jar.
        """
        if not isinstance(values, _知乎_http_session_Mapping):
            raise TypeError('account cookies must be a mapping')
        copied = dict(values)
        if any((name not in ('q_c0', 'z_c0') for name in copied)):
            raise ValueError('unsupported account cookie name')
        if any((not isinstance(value, str) or not value or any((ord(char) < 33 or ord(char) > 126 or char in ';,' for char in value)) for value in copied.values())):
            raise ValueError('invalid account cookie value')
        host = 'api.zhihu.com'
        with self._lock:
            for cookie in list(self._jar):
                domain = cookie.domain.lstrip('.')
                if cookie.name in ('q_c0', 'z_c0') and (host == domain or host.endswith('.' + domain)):
                    self._jar.clear(cookie.domain, cookie.path, cookie.name)
            for name, value in copied.items():
                self._jar.set_cookie(_知乎_http_session_http.cookiejar.Cookie(version=0, name=name, value=value, port=None, port_specified=False, domain=host, domain_specified=False, domain_initial_dot=False, path='/', path_specified=True, secure=True, expires=None, discard=True, comment=None, comment_url=None, rest={}, rfc2109=False))

    def send_without_cookies(self, url, data, headers, timeout):
        """Send public metadata without any Cookie header or jar access."""
        return self._send(url, data, headers, timeout, use_cookies=False)
_知乎_http_session_HttpSession = HttpSession
del HttpSession
_知乎_http_session___all__ = ['HttpSession', 'ResponseTooLarge']

# ===== 知乎协议：client =====

"""只传分享链接即可发起匿名请求的纯 Python 客户端，仅依赖标准库与本包源码。

运行时不读取 Cookie 文件、数据库或环境变量，不使用模拟器/ADB/APK/设备日志。
默认传输禁用环境代理和 HTTP 重定向，最多读取 1 MiB 响应。默认自动申请并在内存
复用匿名会话与 SDK 注册结果，无需用户账号。Cookie/headers 或 transport 为可选的
显式注入；不自动寻找已有用户会话，不提供设备兜底。

换票成功时从本次服务端返回的路由读取书籍 ID。服务端拒绝时保留状态、错误码和消息。
"""
import http.client as _知乎_导入子模块
import http as _知乎_client_http
del _知乎_导入子模块
import json as _知乎_client_json
import math as _知乎_client_math
import re as _知乎_client_re
import threading as _知乎_client_threading
import time as _知乎_client_time
import urllib.error as _知乎_导入子模块
import urllib as _知乎_client_urllib
del _知乎_导入子模块
import urllib.request as _知乎_导入子模块
import urllib as _知乎_client_urllib
del _知乎_导入子模块
from dataclasses import asdict as _知乎_client_asdict, dataclass as _知乎_client_dataclass, field as _知乎_client_field, replace as _知乎_client_replace
from typing import Callable as _知乎_client_Callable, Mapping as _知乎_client_Mapping
from urllib.parse import urlsplit as _知乎_client_urlsplit
_知乎_client_PreparedRequest = _知乎_app_protocol_PreparedRequest
_知乎_client_encrypt_wire_request = _知乎_app_protocol_encrypt_wire_request
_知乎_client_normalize_header_values = _知乎_app_protocol_normalize_header_values
_知乎_client_reference_headers = _知乎_app_profile_reference_headers
_知乎_client_PUBLIC_REFERENCE_WINDOW_WIDTH = _知乎_content_PUBLIC_REFERENCE_WINDOW_WIDTH
_知乎_client_ReaderQueryContext = _知乎_content_ReaderQueryContext
_知乎_client_StoryContent = _知乎_content_StoryContent
_知乎_client_StoryContentError = _知乎_content_StoryContentError
_知乎_client_read_public_content = _知乎_content_read_public_content
_知乎_client_resolve_reader_window_width = _知乎_content_resolve_reader_window_width
_知乎_client_decode_offline = _知乎_offline_decode
_知乎_client_parse = _知乎_parser_parse
_知乎_client_AnonymousSession = _知乎_session_AnonymousSession
_知乎_client_SessionBootstrapError = _知乎_session_SessionBootstrapError
_知乎_client_FingerprintSession = _知乎_fingerprint_FingerprintSession
_知乎_client_FingerprintBootstrapError = _知乎_fingerprint_FingerprintBootstrapError
_知乎_client_RESTORE_OK_STATUS = _知乎_share_exchange_RESTORE_OK_STATUS
_知乎_client_build_restore_request = _知乎_share_exchange_build_restore_request
_知乎_client_HttpSession = _知乎_http_session_HttpSession
_知乎_client__ResponseTooLarge = _知乎_http_session_ResponseTooLarge
_知乎_client__NoRedirect = _知乎_http_session__NoRedirect
_知乎_client_MAX_RESPONSE_BYTES = 1024 * 1024
_知乎_client__RESTORE_REFUSALS = {401: 'illegal_request', 403: 'access_denied', 429: 'rate_limited', 451: 'access_denied', 50002: 'interface_forbidden', 40362: 'risk_control', 40353: 'access_denied', 50004: 'login_required'}
_知乎_client_Transport = _知乎_client_Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]

def _reject_nonfinite_json(value):
    raise ValueError('non-finite JSON number')
_知乎_client__reject_nonfinite_json = _reject_nonfinite_json
del _reject_nonfinite_json

class _AccountHeaderMap(dict):

    def __init__(self, values, cookies):
        super().__init__(values)
        self.account_cookies = dict(cookies)
_知乎_client__AccountHeaderMap = _AccountHeaderMap
del _AccountHeaderMap

@_知乎_client_dataclass
class BookIdResult:
    url: str
    ok: bool = False
    book_id: str | None = None
    section_id: str | None = None
    chapter_id: str | None = None
    source: str | None = None
    reason: str | None = None
    detail: str | None = None
    http_status: int | None = None
    business_status: int | str | None = None
    error_code: int | str | None = None
    message: str | None = None
    router: str | None = None
    ticket_type: str | None = None
    notes: list[str] = _知乎_client_field(default_factory=list)
    resource_type: str | None = None
    resource_id: str | None = None
    answer_id: str | None = None
    request_attempts: int = 0

    @property
    def bookid(self) -> str | None:
        return self.book_id

    def to_dict(self) -> dict:
        result = _知乎_client_asdict(self)
        result['bookid'] = self.book_id
        return result
_知乎_client_BookIdResult = BookIdResult
del BookIdResult

class BookIdResolutionError(RuntimeError):
    """get_bookid 未取得本次书籍 ID；result 保留结构化失败信息。"""

    def __init__(self, result: _知乎_client_BookIdResult):
        self.result = result
        self.reason = result.reason
        self.http_status = result.http_status
        self.business_status = result.business_status
        self.error_code = result.error_code
        self.message = result.message
        parts = ['未获取到 bookid', result.reason or 'unknown_error']
        if result.http_status is not None:
            parts.append(f'HTTP {result.http_status}')
        if result.message:
            parts.append(result.message)
        super().__init__('；'.join(parts))
_知乎_client_BookIdResolutionError = BookIdResolutionError
del BookIdResolutionError

def _read_limited(response) -> bytes:
    length = response.headers.get('Content-Length') if response.headers else None
    try:
        declared_length = int(length) if length is not None else None
    except (TypeError, ValueError):
        declared_length = None
    if declared_length is not None and declared_length > _知乎_client_MAX_RESPONSE_BYTES:
        raise _知乎_client__ResponseTooLarge('响应超出大小限制')
    body = response.read(_知乎_client_MAX_RESPONSE_BYTES + 1)
    if len(body) > _知乎_client_MAX_RESPONSE_BYTES:
        raise _知乎_client__ResponseTooLarge('响应超出大小限制')
    return body
_知乎_client__read_limited = _read_limited
del _read_limited

def _urllib_transport(url: str, data: bytes | None, headers: dict[str, str], timeout: float) -> tuple[int, bytes]:
    opener = _知乎_client_urllib.request.build_opener(_知乎_client_urllib.request.ProxyHandler({}), _知乎_client__NoRedirect())
    request = _知乎_client_urllib.request.Request(url, data=data, headers=headers, method='GET' if data is None else 'POST')
    try:
        response = opener.open(request, timeout=timeout)
    except _知乎_client_urllib.error.HTTPError as exc:
        response = exc
    with response:
        status = response.getcode()
        try:
            body = _知乎_client__read_limited(response)
        except _知乎_client__ResponseTooLarge as exc:
            exc.http_status = status
            raise
        return (status, body)
_知乎_client__urllib_transport = _urllib_transport
del _urllib_transport

def _merge_headers(cookie: str | None, headers: _知乎_client_Mapping[str, str] | None) -> dict[str, str]:
    result = _知乎_client_reference_headers()
    result['Content-Type'] = 'application/json; charset=UTF-8'
    if cookie is not None:
        if not isinstance(cookie, str):
            raise TypeError('cookie 必须是字符串或 None')
        if any((char in cookie for char in '\r\n\x00')):
            raise ValueError('cookie 不能包含换行或空字符')
        if cookie:
            result['Cookie'] = cookie
    if headers is not None:
        if not isinstance(headers, _知乎_client_Mapping):
            raise TypeError('headers 必须是字符串映射或 None')
        for name, value in headers.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise TypeError('请求头名称和值必须为字符串')
            if not _知乎_client_re.fullmatch("[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
                raise ValueError('请求头名称不合法')
            if any((char in value for char in '\r\n\x00')):
                raise ValueError('请求头值不能包含换行或空字符')
            for existing in list(result):
                if existing.lower() == name.lower():
                    del result[existing]
            result[name] = value
    return _知乎_client_normalize_header_values(result)
_知乎_client__merge_headers = _merge_headers
del _merge_headers

def _prepare_environment(headers, explicit_headers, context):
    """Freeze only declared UA/network/App providers for this client.

    Explicit nonempty metadata/network headers win over providers; the App's
    unconditional UA provider still wins. Reference defaults are not explicit
    caller input. Security providers retain their existing business-request
    timing; this preparation does not decorate CloudID or SDK bootstrap.
    """
    runtime = context.global_runtime_headers
    if runtime is None:
        return headers, context
    result = dict(headers)
    explicit_names = {name.lower() for name in (explicit_headers or {})}

    def read(name):
        return next((value for key, value in result.items() if key.lower() == name), None)

    def write(name, value):
        _知乎_api_headers__valid_value(value)
        for key in list(result):
            if key.lower() == name:
                del result[key]
        result[name] = value.strip(' \t')

    if runtime.user_agent_provider is not None or runtime.user_agent is not None:
        value = runtime.user_agent_provider.get() if runtime.user_agent_provider is not None else runtime.user_agent
        write('user-agent', value)
    metadata = runtime.app_metadata_provider
    if metadata is not None:
        for name, method in (('x-api-version', 'api_version'), ('x-app-version', 'app_version'),
                             ('x-app-za', 'app_za'), ('x-app-bundleid', 'bundle_id'),
                             ('x-app-flavor', 'flavor'), ('x-app-build', 'app_build')):
            if name not in explicit_names or read(name) in (None, ''):
                write(name, getattr(metadata, method)())
    if runtime.network_type_provider is not None or runtime.network_type is not None:
        if 'x-network-type' not in explicit_names or read('x-network-type') in (None, ''):
            value = runtime.network_type_provider.get() if runtime.network_type_provider is not None else runtime.network_type
            write('x-network-type', value)
    frozen_runtime = _知乎_client_replace(
        runtime, user_agent=read('user-agent'), user_agent_provider=None,
        network_type=read('x-network-type'), network_type_provider=None,
        app_metadata_provider=None,
    )
    return result, _知乎_client_replace(context, global_runtime_headers=frozen_runtime)
_知乎_client__prepare_environment = _prepare_environment
del _prepare_environment

def _prepare_device_info(device_info, headers):
    """Copy explicit bootstrap fields and bind shared declared App metadata.

    This client's local form limit is 64 KiB, not a recovered server limit.
    Hardware and network codes are not inferred from the host or header text.
    """
    if device_info is not None and not isinstance(device_info, _知乎_client_Mapping):
        raise TypeError('device_info must be a mapping or None')
    explicit = device_info is not None
    copied = dict(device_info) if explicit else _知乎_guest_bootstrap_minimal_device_info()
    timezone_offset = (copied['tz_of'] if explicit and 'tz_of' in copied
                       else _知乎_app_profile_raw_timezone_offset_seconds())
    copied['tz_of'] = _知乎_app_profile_validate_timezone_offset_seconds(timezone_offset)
    metadata = {'app_build': _知乎_app_profile_software_build_code(headers)}
    for field_name, header_name in (('app_version', 'x-app-version'), ('bundle_id', 'x-app-bundleid')):
        metadata[field_name] = next((value for name, value in headers.items() if name.lower() == header_name), None)
    for field_name, expected in metadata.items():
        if explicit and field_name in copied:
            value = copied[field_name]
            if value is None or _知乎_guest_bootstrap__form_value(value) != expected:
                raise ValueError('device_info App metadata conflicts with request headers')
        else:
            copied[field_name] = expected
    if len(_知乎_guest_bootstrap_build_bootstrap_form(copied)) > 64 * 1024:
        raise ValueError('device_info form exceeds the client size limit')
    return copied, timezone_offset
_知乎_client__prepare_device_info = _prepare_device_info
del _prepare_device_info

def _prepare_request(url: str, data: bytes, headers: dict[str, str]) -> _知乎_client_PreparedRequest:
    encrypt = _知乎_bangcle_crypto_encrypt
    return _知乎_client_encrypt_wire_request(data, headers, encrypt=encrypt)
_知乎_client__prepare_request = _prepare_request
del _prepare_request

def _status_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and 1 <= len(value) <= 12 and value.isascii() and value.isdigit():
        return int(value)
    return None
_知乎_client__status_number = _status_number
del _status_number

def _retryable_restore_exception(exc: Exception) -> bool:
    """Retry only a typed transient transport failure, never an error string."""
    if isinstance(exc, _知乎_client_urllib.error.URLError):
        exc = exc.reason
    return isinstance(exc, (TimeoutError, ConnectionError, _知乎_client_http.client.RemoteDisconnected, _知乎_client_http.client.IncompleteRead))
_知乎_client__retryable_restore_exception = _retryable_restore_exception
del _retryable_restore_exception

def _retryable_restore_response(status: int, body: str | bytes) -> bool:
    """Gateway failures can recover; structured service errors take priority."""
    if status not in (502, 503, 504):
        return False
    try:
        payload = _知乎_client_json.loads(body)
    except (TypeError, ValueError, UnicodeError):
        return True
    if not isinstance(payload, dict):
        return True
    error = payload.get('error')
    if error is not None and (not isinstance(error, dict)):
        return False
    if error:
        return False
    code = payload.get('code')
    if code is not None and _知乎_client__status_number(code) not in (0, 200):
        return False
    for business in (payload.get('status_code'), payload.get('statusCode')):
        if business is not None and _知乎_client__status_number(business) != _知乎_client_RESTORE_OK_STATUS:
            return False
    return True
_知乎_client__retryable_restore_response = _retryable_restore_response
del _retryable_restore_response

def _first_restore_refusal(values):
    for value in values:
        if isinstance(value, str) and len(value) > 12:
            continue
        reason = _知乎_client__RESTORE_REFUSALS.get(_知乎_client__status_number(value))
        if reason:
            return (value, reason)
    return (None, None)
_知乎_client__first_restore_refusal = _first_restore_refusal
del _first_restore_refusal

def _decode_response(result: _知乎_client_BookIdResult, status: int, body: str | bytes) -> _知乎_client_BookIdResult:
    result.http_status = status
    if status < 0:
        result.reason = 'network_error'
        result.detail = '传输层未收到有效 HTTP 响应'
        return result
    if 300 <= status < 400:
        result.reason = 'redirect_not_allowed'
        result.detail = '已拒绝 HTTP 跳转，显式认证信息不会转发到其它地址'
        return result
    text = body.decode('utf-8', 'replace') if isinstance(body, bytes) else body
    try:
        payload = _知乎_client_json.loads(text)
    except (TypeError, ValueError):
        result.reason = 'bad_json' if status == 200 else 'http_error'
        result.detail = '服务端响应不是合法 JSON'
        return result
    if not isinstance(payload, dict):
        result.reason = 'invalid_response' if status == 200 else 'http_error'
        result.detail = '服务端 JSON 顶层必须为对象'
        return result
    business_values = tuple((value for value in (payload.get('status_code'), payload.get('statusCode')) if value is not None))
    business = next(iter(business_values), None)
    business_refusal, business_reason = _知乎_client__first_restore_refusal(business_values)
    if business_reason:
        business = business_refusal
    else:
        business = next((value for value in business_values if _知乎_client__status_number(value) != _知乎_client_RESTORE_OK_STATUS), business)
    result.business_status = business if _知乎_client__status_number(business) is not None else None
    raw_error = payload.get('error')
    error = raw_error if isinstance(raw_error, dict) else {}
    code_values = tuple((value for value in (payload.get('code'), error.get('code')) if value is not None))
    code = next(iter(code_values), None)
    code_refusal, code_reason = _知乎_client__first_restore_refusal(code_values)
    if code_reason:
        code = code_refusal
    else:
        code = next((value for value in code_values if _知乎_client__status_number(value) not in (0, 200)), code)
    result.error_code = code if _知乎_client__status_number(code) is not None else None
    message = payload.get('message') or error.get('message')
    result.message = message if isinstance(message, str) else None
    malformed_status = any((_知乎_client__status_number(value) is None for value in (*business_values, *code_values))) or (raw_error is not None and (not isinstance(raw_error, dict)))
    business_failure = any((_知乎_client__status_number(value) != _知乎_client_RESTORE_OK_STATUS for value in business_values)) or any((_知乎_client__status_number(value) not in (0, 200) for value in code_values)) or bool(error)
    if code_reason or business_reason:
        result.reason = code_reason or business_reason
    elif status == 401:
        result.reason = 'login_required'
    elif status in (403, 429, 451):
        result.reason = _知乎_client__RESTORE_REFUSALS[status]
    elif malformed_status:
        result.reason = 'invalid_response'
        result.detail = '服务端状态或错误字段格式不合法'
    elif business_failure:
        result.reason = 'business_error'
    elif status != 200:
        result.reason = 'http_error'
    elif not business_values:
        result.reason = 'invalid_response'
        result.detail = '服务端未提供有效的业务状态码'
    if result.reason:
        result.detail = result.detail or result.message or '服务端未确认换票成功'
        return result
    data = payload.get('data')
    router = data.get('router') if isinstance(data, dict) else None
    if not isinstance(router, str) or not router:
        result.reason = 'no_router'
        result.detail = '换票响应没有 data.router'
        return result
    result.router = router
    matches = _知乎_client_parse(router).matches
    if len(matches) != 1 or not matches[0].matched or matches[0].url != router or (matches[0].raw_url != router) or (matches[0].source_form == 'share_text'):
        result.reason = 'invalid_router'
        result.detail = 'data.router 必须是一条完整的知乎资源链接'
        return result
    landing = _知乎_client_decode_offline(router)
    if not landing.ok or not landing.book_id:
        if len(matches) == 1:
            match = matches[0]
            if match.matched and match.resource_type == 'answer' and (match.url == router) and (match.raw_url == router) and (match.source_form != 'share_text'):
                route = _知乎_client_urlsplit(router)
                path = (route.netloc + route.path).lstrip('/') if route.scheme.lower() == 'zhihu' else route.path
                pattern = '(?:answer|answers)/[0-9]+/?' if route.scheme.lower() == 'zhihu' else '/(?:question/[0-9]+/)?answer/[0-9]+/?'
                if route.username is None and route.password is None and _知乎_client_re.fullmatch(pattern, path):
                    result.resource_type = 'answer'
                    result.resource_id = result.answer_id = match.ids['answer_id']
                    result.source = 'direct'
                    result.reason = 'non_book_resource'
                    result.detail = '换票成功，data.router 指向知乎回答；回答 ID 不能作为 bookid'
                    result.notes.append('回答 ID 来自本次传输返回的成功响应 data.router')
                    return result
        result.reason = 'invalid_router'
        result.detail = 'data.router 不是受支持的知乎书籍或回答链接'
        return result
    result.ok = True
    result.book_id = landing.book_id
    result.resource_type = 'paid_content'
    result.resource_id = landing.book_id
    result.section_id = landing.section_id
    result.chapter_id = landing.chapter_id
    result.source = 'direct'
    result.notes.append('书籍 ID 来自本次传输返回的成功响应 data.router')
    return result
_知乎_client__decode_response = _decode_response
del _decode_response

def _会话失败错误(error_type, reason, detail, error):
    """保留初始化的受控数字诊断，不保存异常对象、响应或票据。"""
    result = error_type(reason, detail, getattr(error, 'http_status', None))
    for name in ('error_code', 'business_status'):
        value = getattr(error, name, None)
        if type(value) is str and _知乎_client_re.fullmatch(r'-?[0-9]{1,11}', value):
            value = int(value)
        setattr(result, name, value if type(value) is int and abs(value) < 10**12 else None)
    stage = getattr(error, 'stage', None)
    result.request_stage = stage if type(stage) is str and stage in (
        'new_flow_check', 'udid', 'udid_guest', 'guest_token', 'session_fields',
        'fingerprint_config', 'fingerprint_register', 'fingerprint_update') else 'unknown'
    name = type(error).__name__
    result.source_error_type = name if name in (
        'SessionBootstrapError', 'FingerprintBootstrapError') else 'Exception'
    return result
_知乎_client__会话失败错误 = _会话失败错误
del _会话失败错误

class ZhihuClient:
    """纯 Python 匿名客户端；无需传入账号、Cookie 或 headers。

    同一实例只在内存中复用自动申请的匿名会话。Cookie/headers 如提供，仅来自
    调用方显式配置，不读取本地用户会话。
    device_info 如提供会在联网前复制校验；App 字段须与最终请求头一致。
    明确提供的环境信息和时区在实例内保持同一快照，不采集宿主硬件。
    transport 如提供，应遵循 (url, data_bytes, headers, timeout) -> (HTTP状态, 响应体)。
    注入传输由调用方管理网络策略；默认传输禁用代理环境和所有重定向。
    最终换票的明确临时故障最多尝试三次，保留相同会话和请求；拒绝、
    初始化错误、协议错误与不明异常不会自动重试。restore_attempts=1 禁用恢复。
    """

    def __init__(self, cookie: str | None=None, headers: _知乎_client_Mapping[str, str] | None=None, timeout: float=15, transport: _知乎_client_Transport | None=None, anonymous: bool=True, restore_attempts: int=3, source_ip: str | None=None, api_context=None, device_info=None):
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or (not _知乎_client_math.isfinite(timeout)) or (timeout <= 0) or (timeout > 300):
            raise ValueError('timeout 必须是大于 0 且不超过 300 的有限秒数')
        if transport is not None and (not callable(transport)):
            raise TypeError('transport 必须是可调用对象或 None')
        if not isinstance(anonymous, bool):
            raise TypeError('anonymous 必须是 bool')
        if isinstance(restore_attempts, bool) or not isinstance(restore_attempts, int) or (not 1 <= restore_attempts <= 3):
            raise ValueError('restore_attempts 必须是 1 至 3 的整数')
        if transport is not None and source_ip is not None:
            raise ValueError('source_ip 不能与自定义 transport 同时指定')
        ApiRequestContext = _知乎_api_headers_ApiRequestContext
        SugerProvider = _知乎_api_headers_SugerProvider
        SugerState = _知乎_api_headers_SugerState
        if api_context is not None and (not isinstance(api_context, ApiRequestContext)):
            raise TypeError('api_context must be ApiRequestContext or None')
        self._api_context = api_context if api_context is not None else ApiRequestContext()
        self.timeout = float(timeout)
        self.restore_attempts = restore_attempts
        self._headers = _知乎_client__merge_headers(cookie, headers)
        self._headers, self._api_context = _知乎_client__prepare_environment(self._headers, headers, self._api_context)
        self._device_info, self._timezone_offset_seconds = _知乎_client__prepare_device_info(device_info, self._headers)
        self._suger_provider = self._api_context.suger_provider if self._api_context.suger_provider is not None else SugerProvider(SugerState())
        source_options = {'source_ip': source_ip} if source_ip is not None else {}
        self._http_session = _知乎_client_HttpSession(max_response_bytes=_知乎_client_MAX_RESPONSE_BYTES, **source_options) if transport is None else None
        self._transport = transport if transport is not None else self._http_session.send
        self._public_transport = transport if transport is not None else self._http_session.send_without_cookies
        explicit_session = any((value for name, value in self._headers.items() if name.lower() in ('authorization', 'cookie')))
        self._anonymous = anonymous and (not explicit_session)
        self._session = None
        self._fingerprint = None
        self._session_lock = _知乎_client_threading.Lock()
        self._account_session = None
        self._account_lock = _知乎_client_threading.RLock()
        self._account_operation_lock = _知乎_client_threading.RLock()
        self._fingerprint_update_lock = _知乎_client_threading.Lock()

    @property
    def account_session(self):
        """Return the explicit in-memory token object; its repr hides secrets."""
        with self._account_lock:
            return self._account_session

    def login_status(self) -> dict:
        """Return account presence/expiry metadata, without tokens or phone."""
        with self._account_lock:
            if self._account_session is None:
                return {'authenticated': False, 'expired': False, 'refresh_available': False, 'cookie_names': []}
            return self._account_session.metadata()

    def _overlay_account_headers(self, headers, *, allow_expired=False):
        LoginError = _知乎_app_login_LoginError
        with self._account_lock:
            account = self._account_session
            if account is None:
                return headers
            if not allow_expired and account.is_expired():
                raise LoginError('access_token_expired')
            result = {name: value for name, value in headers.items() if name.lower() not in ('authorization', 'cookie')}
            old_cookie = next((value for name, value in headers.items() if name.lower() == 'cookie'), '')
            other_cookies = [part.strip() for part in old_cookie.split(';') if part.strip() and part.partition('=')[0].strip() not in ('q_c0', 'z_c0')]
            account_headers = account.headers()
            result['Authorization'] = account_headers['Authorization']
            if account_headers.get('Cookie'):
                other_cookies.append(account_headers['Cookie'])
            if other_cookies:
                result['Cookie'] = '; '.join(other_cookies)
            return _知乎_client__AccountHeaderMap(result, account.cookies)

    def _account_transport_for(self, headers):
        cookies = getattr(headers, 'account_cookies', None)
        if self._http_session is None or cookies is None:
            return self._transport

        def send(url, data, outgoing, timeout):
            return self._http_session.send_account(url, data, outgoing, timeout, account_cookies=cookies)
        return send

    def _send_account_request(self, request):
        LoginError = _知乎_app_login_LoginError
        intercept_wire_request = _知乎_app_protocol_intercept_wire_request
        DEFAULT_ENCRYPT_VERSION = _知乎_app_protocol_DEFAULT_ENCRYPT_VERSION
        decorate_reader_headers = _知乎_api_headers_decorate_reader_headers
        APP_ID = _知乎_app_profile_APP_ID
        encrypt = _知乎_bangcle_crypto_encrypt
        APP_CLIENT_ID = _知乎_session_APP_CLIENT_ID
        import base64
        path = _知乎_client_urlsplit(request.url).path
        stage = {'/api/account/prod/auth/digits': 'auth_digits',
                 '/api/account/prod/sign_in': 'sign_in',
                 '/captcha': {'GET': 'captcha_check', 'PUT': 'captcha_get', 'POST': 'captcha_verify'}.get(request.method, 'account')}.get(path, 'account')
        try:
            headers = self._request_headers(_allow_expired_account=True)
        except (_知乎_client_SessionBootstrapError, _知乎_client_FingerprintBootstrapError) as error:
            raise LoginError(
                'session_initialization_failed', stage=error.stage, cause_reason=error.reason,
                http_status=error.http_status, error_code=error.error_code, business_status=error.business_status,
            ) from None
        transport = self._account_transport_for(headers)
        account_cookies = getattr(headers, 'account_cookies', None)
        headers = {name: value for name, value in headers.items() if name.lower() not in ('content-type', 'content-length')}
        for name, value in request.headers.items():
            headers = {key: item for key, item in headers.items() if key.lower() != name.lower()}
            headers[name] = value
        if not any((key.lower() == 'authorization' and value for key, value in headers.items())):
            headers['Authorization'] = 'oauth ' + APP_CLIENT_ID
        if not any((key.lower() == 'x-app-id' and value for key, value in headers.items())):
            headers['x-app-id'] = APP_ID
        cloud_id = self._session.udid if isinstance(self._session, _知乎_client_AnonymousSession) and self._api_context.suger_provider is None else None
        decorated = decorate_reader_headers(request.url, headers, self._api_context, default_suger_provider=self._suger_provider, default_cloud_id=cloud_id)
        fields = getattr(decorated, 'wire_header_items', None)
        if fields is None:
            fields = tuple(decorated.items()) + getattr(decorated, 'extra_header_fields', ())
        body = request.body
        if request.encrypt_body:
            body = base64.b64encode(encrypt(body))
            fields = tuple(((key, value) for key, value in fields if key.lower() not in ('content-length', 'x-zse-93', 'x-zse-96')))
            fields += (('X-Zse-93', DEFAULT_ENCRYPT_VERSION),)
        signed = intercept_wire_request(request.url, body, fields, encrypt=encrypt)
        try:
            if request.method in ('GET', 'POST'):
                status, raw = transport(request.url, signed.body, signed.headers, self.timeout)
            else:
                explicit = getattr(self._http_session or self._transport, 'request', None)
                if not callable(explicit):
                    raise LoginError('explicit_method_transport_required', stage=stage)
                options = {'account_cookies': account_cookies} if self._http_session is not None else {}
                status, raw = explicit(request.method, request.url, signed.body, signed.headers, self.timeout, **options)
        except LoginError:
            raise
        except _知乎_client__ResponseTooLarge:
            raise LoginError('response_too_large', stage=stage) from None
        except Exception:
            raise LoginError('network_error', stage=stage) from None
        if type(status) is not int or not isinstance(raw, (bytes, str)):
            raise LoginError('invalid_response', stage=stage, http_status=status)
        try:
            raw_bytes = raw.encode('utf-8') if isinstance(raw, str) else raw
            if len(raw_bytes) > _知乎_client_MAX_RESPONSE_BYTES:
                raise LoginError('response_too_large', stage=stage, http_status=status)
            payload = _知乎_client_json.loads(raw_bytes.decode('utf-8', 'strict'))
        except LoginError:
            raise
        except (ValueError, UnicodeError, RecursionError):
            raise LoginError('invalid_response', stage=stage, http_status=status) from None
        if not isinstance(payload, dict):
            raise LoginError('invalid_response', stage=stage, http_status=status)
        error = payload.get('error')
        error_code = error.get('code') if isinstance(error, dict) else None
        if isinstance(error_code, str):
            digits = error_code[1:] if error_code.startswith('-') else error_code
            error_code = int(error_code) if digits.isascii() and digits.isdecimal() and (1 <= len(digits) <= 12) else None
        if type(error_code) is not int or abs(error_code) >= 10 ** 12:
            error_code = None
        if not 200 <= status < 300 or error:
            reason = ('captcha_required' if error_code in {120001, 120002, 120005}
                      and stage in {'auth_digits', 'sign_in', 'captcha_verify'}
                      else 'rate_limited' if status == 429 else 'service_rejected')
            raise LoginError(reason, stage=stage, http_status=status, error_code=error_code)
        return payload

    def _install_account_session(self, account):
        with self._account_lock:
            if self._http_session is not None:
                self._http_session.replace_account_cookies(account.cookies)
            self._account_session = account

    def install_account_session(self, account):
        """安装调用方显式提供的账号；不会读取凭据文件或触发登录。"""
        AccountSession = _知乎_app_login_AccountSession
        if not isinstance(account, AccountSession):
            raise TypeError('account must be AccountSession')
        with self._account_operation_lock:
            with self._session_lock:
                self._install_account_session(account)
                self._anonymous = False
        return account.metadata()

    def get_self_profile(self) -> dict:
        """同一账号签名 GET 读取个人资料；单次请求、完整且至多 1 MiB JSON。"""
        LoginError = _知乎_app_login_LoginError
        limit = 1024 * 1024
        request_started = False
        try:
            with self._account_operation_lock:
                with self._account_lock:
                    if self._account_session is None:
                        raise LoginError('account_session_required')
                transport = self._signed_reader_transport()
                request_started = True
                try:
                    response = transport('https://api.zhihu.com/people/self', None, {'Accept': 'application/json'}, self.timeout)
                except (TimeoutError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                        _知乎_client_http.client.RemoteDisconnected) as error:
                    reason = 'self_profile_timeout' if isinstance(error, TimeoutError) else 'self_profile_disconnected'
                    raise LoginError(reason, stage='self_get') from None
                except _知乎_client_urllib.error.URLError as error:
                    cause = error.reason
                    if isinstance(cause, TimeoutError):
                        raise LoginError('self_profile_timeout', stage='self_get') from None
                    if isinstance(cause, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                                          _知乎_client_http.client.RemoteDisconnected)):
                        raise LoginError('self_profile_disconnected', stage='self_get') from None
                    raise LoginError('self_profile_network_error', stage='self_get') from None
            if not isinstance(response, tuple) or len(response) != 2:
                raise LoginError('invalid_self_profile_response', stage='self_get')
            status, raw = response
            if type(status) is not int or status != 200:
                code = None
                if isinstance(raw, (str, bytes)):
                    encoded = raw.encode('utf-8') if isinstance(raw, str) else raw
                    if len(encoded) <= limit:
                        try:
                            rejected = _知乎_client_json.loads(encoded.decode('utf-8', 'strict'),
                                parse_constant=_知乎_client__reject_nonfinite_json)
                            error = rejected.get('error') if isinstance(rejected, dict) else None
                            value = error.get('code') if isinstance(error, dict) else None
                            if type(value) is int and abs(value) < 10 ** 12:
                                code = value
                        except (ValueError, UnicodeError, TypeError, RecursionError):
                            pass
                raise LoginError('self_profile_http_error', stage='self_get',
                    http_status=status if type(status) is int and 100 <= status <= 599 else None, error_code=code)
            if not isinstance(raw, (str, bytes)):
                raise LoginError('invalid_self_profile_response', stage='self_get', http_status=200)
            encoded = raw.encode('utf-8') if isinstance(raw, str) else raw
            if len(encoded) > limit:
                raise LoginError('self_profile_response_too_large', stage='self_get', http_status=200)
            payload = _知乎_client_json.loads(encoded.decode('utf-8'), parse_constant=_知乎_client__reject_nonfinite_json)
            if not isinstance(payload, dict):
                raise LoginError('invalid_self_profile_response', stage='self_get', http_status=200)
            if payload.get('error'):
                error = payload['error']
                code = error.get('code') if isinstance(error, dict) else None
                raise LoginError('self_profile_api_error', stage='self_get', http_status=200, error_code=code if type(code) is int else None)
            return payload
        except LoginError:
            raise
        except _知乎_client__ResponseTooLarge:
            raise LoginError('self_profile_response_too_large', stage='self_get') from None
        except (ValueError, UnicodeError, TypeError, RecursionError):
            raise LoginError('invalid_self_profile_response', stage='self_get') from None
        except Exception:
            raise LoginError('self_profile_network_error', stage='self_get' if request_started else 'self_prepare') from None

    def _perform_account_login(self, request):
        AccountSession = _知乎_app_login_AccountSession
        with self._account_operation_lock:
            account = AccountSession.from_response(self._send_account_request(request))
            self._install_account_session(account)
            return account.metadata()

    def _read_signed_object(self, url: str, *, api_version: str | None=None) -> dict:
        """内部固定只读端点：同会话签名、一次 GET、完整 UTF-8 JSON 对象。"""
        LoginError = _知乎_app_login_LoginError
        headers = {'Accept': 'application/json'}
        if api_version is not None:
            headers['x-api-version'] = api_version
        safe_status = None
        try:
            with self._account_operation_lock:
                transport = self._signed_reader_transport()
                response = transport(url, None, headers, self.timeout)
            if not isinstance(response, tuple) or len(response) != 2:
                raise _知乎_client_StoryContentError('invalid_response', '知乎返回了无效资料')
            status, raw = response
            safe_status = status if type(status) is int and 100 <= status <= 599 else None
            successful = type(status) is int and status == 200
            if not successful:
                # 拒绝响应只提取有界 JSON 的数字码，原文不进入异常和日志。
                code = None
                if isinstance(raw, (str, bytes)):
                    try:
                        encoded = raw.encode('utf-8') if isinstance(raw, str) else raw
                        if len(encoded) <= _知乎_client_MAX_RESPONSE_BYTES:
                            payload = _知乎_client_json.loads(encoded.decode('utf-8'), parse_constant=_知乎_client__reject_nonfinite_json)
                            error = payload.get('error') if isinstance(payload, dict) else None
                            value = error.get('code') if isinstance(error, dict) else None
                            code = value if type(value) is int and abs(value) < 10**12 else None
                    except (ValueError, UnicodeError, RecursionError):
                        pass
                raise _知乎_client_StoryContentError('http_error', '知乎资料请求未成功', safe_status, error_code=code)
            if not isinstance(raw, (str, bytes)):
                raise _知乎_client_StoryContentError('invalid_response', '知乎返回了无效资料', 200)
            encoded = raw.encode('utf-8') if isinstance(raw, str) else raw
            if len(encoded) > _知乎_client_MAX_RESPONSE_BYTES:
                raise _知乎_client_StoryContentError('response_too_large', '知乎资料响应超出大小限制', 200)
            payload = _知乎_client_json.loads(encoded.decode('utf-8'), parse_constant=_知乎_client__reject_nonfinite_json)
            if not isinstance(payload, dict):
                raise _知乎_client_StoryContentError('invalid_response', '知乎返回了无效资料', 200)
            if payload.get('error'):
                error = payload['error']
                value = error.get('code') if isinstance(error, dict) else None
                code = value if type(value) is int and abs(value) < 10**12 else None
                raise _知乎_client_StoryContentError('api_error', '知乎拒绝了本次资料请求', 200, error_code=code)
            return payload
        except (LoginError, _知乎_client_StoryContentError, _知乎_client_SessionBootstrapError, _知乎_client_FingerprintBootstrapError):
            raise
        except _知乎_client__ResponseTooLarge:
            raise _知乎_client_StoryContentError('response_too_large', '知乎资料响应超出大小限制') from None
        except (ValueError, UnicodeError, TypeError, RecursionError):
            raise _知乎_client_StoryContentError('invalid_response', '知乎返回了无效资料', safe_status) from None
        except Exception:
            raise _知乎_client_StoryContentError('network_error', '无法连接知乎资料接口') from None

    def get_book_detail(self, bookid: str) -> dict:
        """APK PaidColumn 详情路径；只返回已核对书号及标题的原始元数据。"""
        if type(bookid) is not str or not _知乎_client_re.fullmatch('[0-9]{1,32}', bookid):
            raise _知乎_client_StoryContentError('invalid_id', '书籍 ID 格式不正确')
        payload = self._read_signed_object('https://api.zhihu.com/pluton/products/' + bookid + '/paid_column/detail')
        identity = payload.get('id')
        if type(identity) is int:
            identity = str(identity) if identity >= 0 else None
        if type(identity) is not str or identity != bookid or type(payload.get('title')) is not str or (not payload['title'].strip()):
            raise _知乎_client_StoryContentError('invalid_response', '知乎返回的书籍资料不匹配', 200)
        return payload

    def get_chapter_detail(self, bookid: str, section_id: str) -> dict:
        """同一 App 游客会话读取章节头；只读取元数据。"""
        if any(type(value) is not str or not _知乎_client_re.fullmatch('[0-9]{1,32}', value)
               for value in (bookid, section_id)):
            raise _知乎_client_StoryContentError('invalid_id', '书章 ID 格式不正确')
        return self._read_signed_object(
            f'https://api.zhihu.com/km-indep-home/manuscript/{bookid}/{section_id}/header')

    def get_chapter_metadata(self, bookid: str, section_id: str) -> dict:
        """只保留 App 当前篇展示资料；响应附带的预览内容不解密、不交付。"""
        if any(type(value) is not str or not _知乎_client_re.fullmatch('[0-9]{1,32}', value)
               for value in (bookid, section_id)):
            raise _知乎_client_StoryContentError('invalid_id', '书章 ID 格式不正确')
        payload = self._read_signed_object(
            'https://api.zhihu.com/remix-pre-web/paid_columns/native_neighbors'
            f'?well_id={bookid}&section_id={section_id}&direction=after'
            f'&window_width={_知乎_client_PUBLIC_REFERENCE_WINDOW_WIDTH}&include_current_id=1')
        rows = payload.get('data')
        if not isinstance(rows, list):
            raise _知乎_client_StoryContentError('invalid_response', '知乎返回了无效资料', 200)
        matches = []
        for row in rows:
            summary = row.get('manuscript_sum') if isinstance(row, dict) else None
            info = summary.get('manuscript_info') if isinstance(summary, dict) else None
            if not isinstance(info, dict):
                continue
            identity = info.get('id')
            if type(identity) not in (str, int) or str(identity) != section_id:
                continue
            parent = info.get('parent')
            if (not isinstance(parent, dict) or type(parent.get('id')) not in (str, int)
                    or str(parent['id']) != bookid):
                raise _知乎_client_StoryContentError('invalid_response', '知乎返回的章节资料不匹配', 200)
            if 'base' in info:
                base = info['base']
                if (not isinstance(base, dict)
                        or any(type(value) not in (str, int) or str(value) != expected
                               for value, expected in ((base.get('id'), section_id),
                                                       (base.get('business_id'), bookid)))):
                    raise _知乎_client_StoryContentError('invalid_response', '知乎返回的章节资料不匹配', 200)
            # 不缓存原始列表、推荐项、render_list、manuscript_content 或未知字段。
            matches.append({
                'id': section_id, 'parent': {'id': bookid},
                'title': info.get('title'), 'is_finished': info.get('is_finished'),
                'word_count_text': info.get('word_count_text'),
            })
        if len(matches) != 1:
            raise _知乎_client_StoryContentError('invalid_response', '知乎返回的章节资料不唯一', 200)
        return matches[0]

    def get_membership_display(self) -> dict:
        """固定的本人会员展示资料；单次有界 GET，不提供下载授权。"""
        with self._account_operation_lock:
            with self._account_lock:
                if self._account_session is None:
                    raise _知乎_app_login_LoginError('account_session_required')
            return self._read_signed_object('https://api.zhihu.com/bazaar/mine/personal_v2')


    def request_sms_code(self, phone_no: str, *, sms_type=None):
        """Send an SMS only when this method is explicitly called."""
        build_sms_request = _知乎_app_login_build_sms_request
        return self._send_account_request(build_sms_request(phone_no, sms_type=sms_type))

    def request_auth_digits(self, username: str, *, sms_type=None):
        build_auth_digits_request = _知乎_app_login_build_auth_digits_request
        payload = self._send_account_request(build_auth_digits_request(username, sms_type=sms_type))
        if payload.get('success') is not True:
            raise _知乎_app_login_LoginError('invalid_response', stage='auth_digits')
        return payload

    def validate_sms_code(self, phone_no: str, digits: str):
        build_validate_digits = _知乎_app_login_build_validate_digits
        return self._send_account_request(build_validate_digits(phone_no, digits))

    def login_sms(self, username: str, digits: str, *, app_scene=None):
        build_sms_login = _知乎_app_login_build_sms_login
        return self._perform_account_login(build_sms_login(username, digits, app_scene=app_scene))

    def login_password(self, username: str, password: str):
        build_password_login = _知乎_app_login_build_password_login
        return self._perform_account_login(build_password_login(username, password))

    def refresh_login(self, *, direct=False):
        LoginError = _知乎_app_login_LoginError
        build_refresh_login = _知乎_app_login_build_refresh_login
        AccountSession = _知乎_app_login_AccountSession
        with self._account_operation_lock:
            with self._account_lock:
                current = self._account_session
                if current is None or not current.refresh_token:
                    raise LoginError('refresh_token_unavailable')
                refresh_token = current.refresh_token
            payload = self._send_account_request(build_refresh_login(refresh_token, direct=direct))
            if not isinstance(payload, _知乎_client_Mapping):
                raise LoginError('invalid_session_response')
            # 官方刷新只替换票据；缺省身份保留原账号，显式冲突不能换号。
            payload = dict(payload)
            if 'uid' not in payload:
                payload['uid'] = current.uid
            if 'user_id' not in payload and current.user_id is not None:
                payload['user_id'] = current.user_id
            account = AccountSession.from_response(payload)
            if (not _知乎_app_login__same_account_uid(account.uid, current.uid)
                    or (current.user_id is not None and account.user_id != current.user_id)):
                raise LoginError('identity_mismatch', cause_reason='refresh_identity_conflict')
            self._install_account_session(account)
            return account.metadata()

    def check_login_environment(self):
        LoginError = _知乎_app_login_LoginError
        build_check_environment = _知乎_app_login_build_check_environment
        with self._account_lock:
            current = self._account_session
            if current is None or not current.refresh_token:
                raise LoginError('refresh_token_unavailable')
            refresh_token = current.refresh_token
        return self._send_account_request(build_check_environment(refresh_token))

    def check_login_captcha(self):
        build_captcha_request = _知乎_app_login_build_captcha_request
        return self._send_account_request(build_captcha_request('check'))

    def get_login_captcha(self):
        build_captcha_request = _知乎_app_login_build_captcha_request
        return self._send_account_request(build_captcha_request('get'))

    def verify_login_captcha(self, input_text: str):
        """Submit user-provided input; never recognize or solve the image."""
        build_captcha_request = _知乎_app_login_build_captcha_request
        return self._send_account_request(build_captcha_request('verify', input_text=input_text))

    def clear_login(self):
        """Clear local account credentials without making a network request."""
        with self._account_operation_lock, self._account_lock:
            if self._http_session is not None:
                self._http_session.replace_account_cookies({})
            self._account_session = None
            for name in list(self._headers):
                if name.lower() == 'authorization' and (not self._headers[name].startswith('oauth ')):
                    del self._headers[name]
                elif name.lower() == 'cookie':
                    parts = [part.strip() for part in self._headers[name].split(';') if part.strip() and part.partition('=')[0].strip() not in ('q_c0', 'z_c0')]
                    if parts:
                        self._headers[name] = '; '.join(parts)
                    else:
                        del self._headers[name]

    def logout(self, *, use_refresh_direct_sign=False):
        LoginError = _知乎_app_login_LoginError
        build_logout_request = _知乎_app_login_build_logout_request
        with self._account_operation_lock:
            with self._account_lock:
                current = self._account_session
                if current is None:
                    raise LoginError('not_logged_in')
                access_token = current.access_token
            payload = self._send_account_request(build_logout_request(access_token, use_refresh_direct_sign=use_refresh_direct_sign))
            if payload.get('success') is False:
                raise LoginError('service_rejected')
            self.clear_login()
            return payload

    def record_msid_init_result(self, value: str | None, *, notify_cloud_id=None, report=None) -> dict:
        """Record a real SDK initialization callback; no implicit persistence."""
        _msid_provider = _知乎_api_headers__msid_provider
        return _msid_provider(self._api_context).sdk_init_result(value, notify_cloud_id=notify_cloud_id, report=report)

    def record_msid_query_result(self, value: str | None, *, notify_cloud_id=None, report=None, persist=None, callback=None) -> dict:
        """Record a real SDK query callback; optional storage is caller-owned."""
        _msid_provider = _知乎_api_headers__msid_provider
        return _msid_provider(self._api_context).sdk_query_result(value, notify_cloud_id=notify_cloud_id, report=report, persist=persist, callback=callback)

    def record_page_event(self, page_id: str | None, *, event_type: str='Show', business_type: str='Page') -> dict:
        """Record an explicit page-show event, not a book/section/request ID.

        The default provider is process-wide like Za. An explicit recent_pages
        queue in api_context isolates a separate event source. No UI lifecycle,
        UUID, static Reader-page value or event is inferred from get_content.
        """
        if not isinstance(event_type, str) or not isinstance(business_type, str):
            raise TypeError('page event and business types must be text')
        PageContext = _知乎_api_headers_PageContext
        _recent_pages = _知乎_api_headers__recent_pages
        pages = _recent_pages(self._api_context)
        if event_type != 'Show' or business_type != 'Page':
            return {'updated': False, **pages.metadata()}
        return pages.add_page(PageContext(page_id))

    def record_dns_client_ip(self, client_ip: str | None, *, is_ipv6: bool=False) -> dict:
        """Record an actual DNS response's client_ip for the Reader decorator.

        This is an explicit provider event, not a DNS query or IP discovery.
        Local source_ip and host lookup results must not be substituted here.
        Default contexts share the process DNS cache, as in the App provider.
        """
        _dns_cache = _知乎_api_headers__dns_cache
        return _dns_cache(self._api_context).record(client_ip, is_ipv6=is_ipv6)

    def session_metadata(self) -> dict | None:
        """匿名状态诊断，不返回令牌、Cookie 或 UDID。"""
        if self._session is None:
            return None
        result = self._session.metadata()
        if self._fingerprint is not None:
            result['fingerprint'] = self._fingerprint.metadata()
        if self._http_session is not None:
            result['http'] = self._http_session.metadata()
        return result

    def _request_headers(self, *, _allow_expired_account=False) -> dict[str, str]:
        result = dict(self._headers)
        if not self._anonymous:
            return self._overlay_account_headers(result, allow_expired=_allow_expired_account)
        result = {name: value for name, value in result.items() if name.lower() not in ('authorization', 'cookie') or value}
        with self._session_lock:
            if self._session is None:
                self._session = _知乎_client_AnonymousSession.bootstrap(self._transport, headers=result, device_info=dict(self._device_info), timeout=self.timeout)
            for name, value in self._session.headers().items():
                for existing in list(result):
                    if existing.lower() == name.lower():
                        del result[existing]
                result[name] = value
            if self._fingerprint is None:
                self._fingerprint = _知乎_client_FingerprintSession.bootstrap(self._transport, headers=result, timeout=self.timeout, timezone_offset_seconds=self._timezone_offset_seconds)
            for name, value in self._fingerprint.headers().items():
                for existing in list(result):
                    if existing.lower() == name.lower():
                        del result[existing]
                result[name] = value
        return self._overlay_account_headers(result, allow_expired=_allow_expired_account)

    def update_fingerprint(self, action: str) -> dict:
        """Send a caller-selected SDK lifecycle event on an initialized client.

        Call only for an actual lifecycle event. This does not infer Android
        privacy/foreground gates or renew a guest identity after rejection.
        Values stay in memory; the returned diagnostic mapping is redacted.
        """
        _知乎_client_FingerprintSession.validate_update_action(action)
        if not self._anonymous or self._session is None or self._fingerprint is None:
            raise _知乎_client_FingerprintBootstrapError('fingerprint_update', 'not_initialized')
        if not self._fingerprint_update_lock.acquire(blocking=False):
            raise _知乎_client_FingerprintBootstrapError('fingerprint_update', 'update_in_progress')
        try:
            headers = self._request_headers()
            return self._fingerprint.update(action, self._account_transport_for(headers), headers=headers, timeout=self.timeout)
        finally:
            self._fingerprint_update_lock.release()

    def decode(self, text: str) -> _知乎_client_BookIdResult:
        offline = _知乎_client_decode_offline(text)
        result = _知乎_client_BookIdResult(url=offline.url)
        if offline.ticket:
            result.ticket_type = offline.ticket['type']
        if offline.ok and offline.book_id:
            result.ok = True
            result.book_id = offline.book_id
            result.resource_type = 'paid_content'
            result.resource_id = offline.book_id
            result.section_id = offline.section_id
            result.chapter_id = offline.chapter_id
            result.source = 'offline'
            result.notes.extend(offline.notes)
            return result
        if offline.ticket is None:
            result.reason = offline.blocked_reason or 'invalid_input'
            result.detail = '；'.join(offline.missing) or '没有可换取书籍 ID 的分享票据'
            return result
        request = _知乎_client_build_restore_request(offline.url)
        data = _知乎_client_json.dumps(request.body, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        try:
            request_headers = self._request_headers()
        except _知乎_client_SessionBootstrapError as exc:
            result.reason = 'anonymous_bootstrap_failed'
            result.detail = str(exc)
            result.http_status = exc.http_status
            result.business_status = exc.business_status
            result.error_code = exc.error_code
            result.message = exc.message
            result.notes.append('匿名初始化阶段：' + exc.stage)
            return result
        except _知乎_client_FingerprintBootstrapError as exc:
            result.reason = 'fingerprint_bootstrap_failed'
            result.detail = str(exc)
            result.http_status = exc.http_status
            result.business_status = exc.business_status
            result.error_code = exc.error_code
            result.notes.append('指纹初始化阶段：' + exc.stage)
            return result
        try:
            prepared = _知乎_client__prepare_request(request.url, data, request_headers)
        except Exception as exc:
            result.reason = 'protocol_error'
            result.detail = f'换票请求加密失败（{type(exc).__name__}）'
            return result
        transport = self._account_transport_for(request_headers)
        for attempt in range(1, self.restore_attempts + 1):
            current = _知乎_client_BookIdResult(url=result.url, ticket_type=result.ticket_type, request_attempts=attempt)
            try:
                raw = transport(request.url, prepared.body, dict(prepared.headers), self.timeout)
                if not isinstance(raw, tuple) or len(raw) != 2:
                    raise TypeError('transport 返回值必须是 (status, body)')
                status, body = raw
                if isinstance(status, bool) or not isinstance(status, int) or (not isinstance(body, (str, bytes))):
                    raise TypeError('transport 响应类型不合法')
                current.http_status = status
                size = len(body) if isinstance(body, bytes) else len(body.encode('utf-8'))
                if size > _知乎_client_MAX_RESPONSE_BYTES:
                    raise _知乎_client__ResponseTooLarge('响应超出大小限制')
            except _知乎_client__ResponseTooLarge as exc:
                observed_status = getattr(exc, 'http_status', None)
                if observed_status is not None:
                    current.http_status = observed_status
                current.reason = 'response_too_large'
                current.detail = f'响应超过 {_知乎_client_MAX_RESPONSE_BYTES} 字节限制'
                return current
            except Exception as exc:
                current.reason = 'network_error'
                current.detail = f'网络传输失败（{type(exc).__name__}）'
                if attempt < self.restore_attempts and _知乎_client__retryable_restore_exception(exc):
                    _知乎_client_time.sleep(0.5 * 2 ** (attempt - 1))
                    continue
                return current
            current = _知乎_client__decode_response(current, status, body)
            if attempt < self.restore_attempts and _知乎_client__retryable_restore_response(status, body):
                _知乎_client_time.sleep(0.5 * 2 ** (attempt - 1))
                continue
            return current

    def get_bookid(self, text: str) -> str:
        result = self.decode(text)
        if not result.ok or not result.book_id:
            raise _知乎_client_BookIdResolutionError(result)
        return result.book_id

    def _signed_reader_transport(self, *, prepare_only=False):
        self._request_headers()

        def reader_transport(url, data, headers, timeout):
            SignedHeaderMap = _知乎_app_protocol_SignedHeaderMap
            _ordered_header_items = _知乎_app_protocol__ordered_header_items
            intercept_wire_request = _知乎_app_protocol_intercept_wire_request
            encrypt = _知乎_bangcle_crypto_encrypt
            base_headers = self._request_headers()
            transport = self._account_transport_for(base_headers)
            merged = dict(base_headers)
            incoming = _ordered_header_items(headers)
            if incoming is None and getattr(headers, 'extra_header_fields', ()):
                incoming = tuple(headers.items()) + tuple(headers.extra_header_fields)
            if incoming is not None:
                incoming = tuple(incoming)
                overridden = {name.lower() for name, value in incoming}
                merged = SignedHeaderMap(tuple(((name, value) for name, value in merged.items() if name.lower() not in overridden)) + incoming)
            for name, value in () if incoming is not None else headers.items():
                for existing in list(merged):
                    if existing.lower() == name.lower():
                        del merged[existing]
                merged[name] = value
            cloud_id = self._session.udid if self._api_context.suger_provider is None and isinstance(self._session, _知乎_client_AnonymousSession) else None
            decorate_reader_headers = _知乎_api_headers_decorate_reader_headers
            outgoing = decorate_reader_headers(url, merged, self._api_context, default_suger_provider=self._suger_provider, default_cloud_id=cloud_id)
            fields = getattr(outgoing, 'wire_header_items', None)
            if fields is None:
                fields = tuple(outgoing.items()) + getattr(outgoing, 'extra_header_fields', ())
            signed = intercept_wire_request(url, data, fields, encrypt=encrypt)
            if prepare_only:
                if self._http_session is None:
                    raise _知乎_client_StoryContentError('invalid_response', '正文异步传输未初始化')
                fields = self._http_session.prepare_account_wire_headers(
                    url, signed.headers, account_cookies=getattr(base_headers, 'account_cookies', None))
                return url, signed.body, tuple(fields), timeout
            return transport(url, signed.body, signed.headers, timeout)
        return reader_transport

    def prepare_content_request(self, text: str):
        """Prepare one signed Reader request; its trans_key stays with this call."""
        result = _知乎_client_decode_offline(text)
        if not result.ok or not result.book_id or not result.section_id:
            raise _知乎_client_StoryContentError('missing_section_id', '请提供带章节的故事链接')
        url, body, trans_key = _知乎_content_prepare_content_request(result.book_id, result.section_id)
        prepared = self._signed_reader_transport(prepare_only=True)(
            url, body, {'Accept': 'application/json', 'Content-Type': 'application/json; charset=UTF-8'}, self.timeout)
        return (*prepared, result.book_id, result.section_id, trans_key)

    def get_content(self, text: str, *, window_width: int | None=_知乎_client_PUBLIC_REFERENCE_WINDOW_WIDTH, width_pixels: int | None=None, system_density: float | None=None, extra_query: _知乎_client_Mapping[str, str] | None=None, reader_context: _知乎_client_ReaderQueryContext | None=None) -> _知乎_client_StoryContent:
        """Read with an explicit width, or supplied Android metrics in None mode.

        The omitted-width360 is the legacy public fixture, not device discovery.
        """
        resolved_width = _知乎_client_resolve_reader_window_width(window_width, width_pixels=width_pixels, system_density=system_density)
        result = self.decode(text)
        if not result.ok or not result.book_id:
            raise _知乎_client_BookIdResolutionError(result)
        if not result.section_id:
            raise _知乎_client_StoryContentError('missing_section_id', '请提供带章节的故事链接')
        try:
            transport = self._signed_reader_transport()
        except (_知乎_client_SessionBootstrapError, _知乎_client_FingerprintBootstrapError) as error:
            raise _知乎_client__会话失败错误(_知乎_client_StoryContentError, 'content_session_failed', '正文请求的匿名会话初始化失败', error) from None
        return _知乎_client_read_public_content(transport, result.book_id, result.section_id, self.timeout, _知乎_client_MAX_RESPONSE_BYTES, window_width=resolved_width, extra_query=extra_query, reader_context=reader_context)

    def get_catalog(self, bookid: str, *, max_pages: int=100, context: str='client'):
        """Read catalog metadata with this client's App session and signing.

        The old public selector is accepted as an alias for the App context.
        A rejected or empty response is returned as incomplete, without retrying
        under a different context.
        """
        StoryCatalogError = _知乎_catalog_StoryCatalogError
        read_catalog = _知乎_catalog_read_catalog
        if not isinstance(bookid, str) or not _知乎_client_re.fullmatch('[0-9]{1,32}', bookid):
            raise ValueError('bookid must contain 1..32 decimal digits')
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or (not 1 <= max_pages <= 1000):
            raise ValueError('max_pages must be between 1 and 1000')
        if context not in ('public', 'client'):
            raise ValueError("context must be 'public' or 'client'")
        try:
            transport = self._signed_reader_transport()
        except (_知乎_client_SessionBootstrapError, _知乎_client_FingerprintBootstrapError) as error:
            raise _知乎_client__会话失败错误(StoryCatalogError, 'catalog_session_failed', '目录请求的匿名会话初始化失败', error) from None
        return read_catalog(transport, bookid, self.timeout, _知乎_client_MAX_RESPONSE_BYTES, max_pages=max_pages)
_知乎_client_ZhihuClient = ZhihuClient
del ZhihuClient

def decode(text: str, *, cookie: str | None=None, headers: _知乎_client_Mapping[str, str] | None=None, timeout: float=15, transport: _知乎_client_Transport | None=None, anonymous: bool=True, source_ip: str | None=None) -> _知乎_client_BookIdResult:
    return _知乎_client_ZhihuClient(cookie=cookie, headers=headers, timeout=timeout, transport=transport, anonymous=anonymous, **{'source_ip': source_ip} if source_ip is not None else {}).decode(text)
_知乎_client_decode = decode
del decode

def get_bookid(text: str, *, cookie: str | None=None, headers: _知乎_client_Mapping[str, str] | None=None, timeout: float=15, transport: _知乎_client_Transport | None=None, anonymous: bool=True, source_ip: str | None=None) -> str:
    return _知乎_client_ZhihuClient(cookie=cookie, headers=headers, timeout=timeout, transport=transport, anonymous=anonymous, **{'source_ip': source_ip} if source_ip is not None else {}).get_bookid(text)
_知乎_client_get_bookid = get_bookid
del get_bookid

def get_content(text: str, *, timeout: float=15, transport: _知乎_client_Transport | None=None, cookie: str | None=None, headers: _知乎_client_Mapping[str, str] | None=None, anonymous: bool=True, source_ip: str | None=None, window_width: int | None=_知乎_client_PUBLIC_REFERENCE_WINDOW_WIDTH, width_pixels: int | None=None, system_density: float | None=None) -> _知乎_client_StoryContent:
    """Read the public chapter text or the preview available without logging in."""
    return _知乎_client_ZhihuClient(timeout=timeout, transport=transport, cookie=cookie, headers=headers, anonymous=anonymous, **{'source_ip': source_ip} if source_ip is not None else {}).get_content(text, window_width=window_width, width_pixels=width_pixels, system_density=system_density)
_知乎_client_get_content = get_content
del get_content

def get_catalog(bookid: str, *, max_pages: int=100, timeout: float=15, transport: _知乎_client_Transport | None=None, cookie: str | None=None, headers: _知乎_client_Mapping[str, str] | None=None, anonymous: bool=True, context: str='client', source_ip: str | None=None):
    return _知乎_client_ZhihuClient(timeout=timeout, transport=transport, cookie=cookie, headers=headers, anonymous=anonymous, **{'source_ip': source_ip} if source_ip is not None else {}).get_catalog(bookid, max_pages=max_pages, context=context)
_知乎_client_get_catalog = get_catalog
del get_catalog
_知乎_client___all__ = ['BookIdResult', 'BookIdResolutionError', 'ZhihuClient', 'decode', 'get_bookid', 'get_content', 'get_catalog']

# ===== 知乎协议：__init__ =====

"""知乎 App 协议私有包；只使用显式会话与标准库。"""
_知乎___init___BookIdResolutionError = _知乎_client_BookIdResolutionError
_知乎___init___BookIdResult = _知乎_client_BookIdResult
_知乎___init___ZhihuClient = _知乎_client_ZhihuClient
_知乎___init___AccountSession = _知乎_app_login_AccountSession
_知乎___init___LoginError = _知乎_app_login_LoginError
_知乎___init___format_login_phone = _知乎_app_login_format_login_phone
_知乎___init___AdPreviewProvider = _知乎_api_headers_AdPreviewProvider
_知乎___init___ApiRequestContext = _知乎_api_headers_ApiRequestContext
_知乎___init___ReaderQueryContext = _知乎_content_ReaderQueryContext
_知乎___init___StoryContent = _知乎_content_StoryContent
_知乎___init___StoryContentError = _知乎_content_StoryContentError
_知乎___init___CatalogChapter = _知乎_catalog_CatalogChapter
_知乎___init___StoryCatalog = _知乎_catalog_StoryCatalog
_知乎___init___StoryCatalogError = _知乎_catalog_StoryCatalogError
_知乎___init___FingerprintBootstrapError = _知乎_fingerprint_FingerprintBootstrapError
_知乎___init___SessionBootstrapError = _知乎_session_SessionBootstrapError
_知乎___init___ReaderDecodeError = _知乎_reader_crypto_ReaderDecodeError
_知乎___init___parse = _知乎_parser_parse
_知乎___init_____all__ = ['ZhihuClient', 'AccountSession', 'ApiRequestContext', 'AdPreviewProvider', 'ReaderQueryContext', 'BookIdResult', 'BookIdResolutionError', 'LoginError', 'format_login_phone', 'StoryContent', 'StoryContentError', 'CatalogChapter', 'StoryCatalog', 'StoryCatalogError', 'FingerprintBootstrapError', 'SessionBootstrapError', 'ReaderDecodeError', 'parse']

# ===== 协议公共入口 =====

BookIdResolutionError = _知乎_client_BookIdResolutionError
BookIdResult = _知乎_client_BookIdResult
ZhihuClient = _知乎_client_ZhihuClient
AccountSession = _知乎_app_login_AccountSession
LoginError = _知乎_app_login_LoginError
format_login_phone = _知乎_app_login_format_login_phone
AdPreviewProvider = _知乎_api_headers_AdPreviewProvider
ApiRequestContext = _知乎_api_headers_ApiRequestContext
ReaderQueryContext = _知乎_content_ReaderQueryContext
StoryContent = _知乎_content_StoryContent
StoryContentError = _知乎_content_StoryContentError
CatalogChapter = _知乎_catalog_CatalogChapter
StoryCatalog = _知乎_catalog_StoryCatalog
StoryCatalogError = _知乎_catalog_StoryCatalogError
FingerprintBootstrapError = _知乎_fingerprint_FingerprintBootstrapError
SessionBootstrapError = _知乎_session_SessionBootstrapError
ReaderDecodeError = _知乎_reader_crypto_ReaderDecodeError
parse = _知乎_parser_parse

# ===== 账号、会员资格与生命周期 =====

"""同一数据库共用的知乎 App 账号，会员核验只接受官方自账号结果。"""

import asyncio
import hashlib
import json
import re
import time
import threading
import uuid
from functools import wraps
from typing import Any, Callable

from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
    已配置运行状态数据库, 获取数据库配置, 读取运行状态值, 比较并更新运行状态值,
)
from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用

_平台同步调用 = 创建平台同步调用("ZHIHU", max_workers=1)
_命名空间, _状态键 = "zhihu_auth", "account"
_不存在 = "\x1e__zhihu_account_absent__\x1e"
_锁表 = globals().get("_锁表", {})
_客户端表 = globals().get("_客户端表", {})
_短会话 = globals().get("_短会话", {})
_操作代次 = globals().get("_操作代次", {})
_已知原值 = globals().get("_已知原值", {})
_发码冷却 = globals().get("_发码冷却", {})
_发码锁 = globals().get("_发码锁") or threading.Lock()
_会员缓存 = globals().get("_会员缓存", {})
_会员核验中 = globals().get("_会员核验中", {})
_会员失败缓存 = globals().get("_会员失败缓存", {})
_使用代次 = globals().get("_使用代次", {})
_在途操作 = globals().get("_在途操作", set())
_服务运行 = globals().get("_服务运行", False)
_服务代次 = globals().get("_服务代次", object())
_停止句柄 = globals().get("_停止句柄")
_等待启动 = globals().get("_等待启动", False)


def 启动知乎账号服务() -> None:
    global _服务运行, _服务代次, _等待启动
    if _停止句柄 is not None and not _停止句柄.done():
        _等待启动 = True
        return
    if not _服务运行:
        _服务代次 = object()
    _服务运行 = True
    _启动知乎分享预取()


def _账号操作(function):
    @wraps(function)
    async def run(*args, **kwargs):
        if not _服务运行:
            raise 知乎账号错误("stale_operation")
        task = asyncio.current_task()
        _在途操作.add(task)
        try:
            return await function(*args, **kwargs)
        finally:
            _在途操作.discard(task)
    return run


def _账号读取(function):
    @wraps(function)
    async def run(*args, **kwargs):
        if not _服务运行:
            if kwargs.get("_严格") is True:
                raise 知乎小说错误("scope", "service_stopped")
            return None
        task = asyncio.current_task()
        already = task in _在途操作
        _在途操作.add(task)
        try:
            return await function(*args, **kwargs)
        finally:
            if not already:
                _在途操作.discard(task)
    return run


class 知乎账号错误(ValueError):
    def __init__(self, category: str, *, protocol_error: BaseException | None = None,
                 identity_reason: str = ""):
        self.category = category
        # 不复制原异常文字、响应、请求或会话；后台另以固定白名单投影这些字段。
        protocol = isinstance(protocol_error, _知乎_app_login_LoginError)
        self.protocol_stage = protocol_error.stage if protocol else "account"
        self.protocol_reason = protocol_error.cause_reason if protocol else "unexpected_error" if protocol_error is not None else ""
        self.login_reason = protocol_error.reason if protocol else ""
        self.http_status = protocol_error.http_status if protocol else None
        self.error_code = protocol_error.error_code if protocol else None
        self.business_status = protocol_error.business_status if protocol else None
        self.source_error_type = type(protocol_error).__name__ if protocol_error is not None else ""
        if category == "identity_mismatch" and identity_reason in {
            "account_session_missing", "account_expired", "profile_invalid",
            "token_identity_invalid", "profile_identity_invalid", "string_identity_conflict",
            "numeric_identity_invalid", "numeric_identity_conflict",
        }:
            self.protocol_stage = "identity_check"
            self.protocol_reason = identity_reason
        super().__init__({
            "invalid_scope": "请先选择机器人", "database_required": "请先配置数据库",
            "invalid_input": "账号参数无效", "stale_operation": "账号操作已结束，请重新操作",
            "state_invalid": "账号状态无效，请重新登录", "login_failed": "知乎登录未完成，请检查后重试",
            "sms_cooldown": "验证码发送过于频繁，请稍后重试", "sms_failed": "验证码发送未完成，请稍后重试", "refresh_failed": "账号刷新未完成，请稍后重试",
            "identity_mismatch": "账号身份未确认，请重新登录", "not_logged_in": "请先登录知乎账号",
            "save_conflict": "账号状态已更新，请刷新后重试", "attempt_expired": "本次登录验证已过期，请重新操作",
            "captcha_required": "请先完成图片验证，再重新提交", "captcha_invalid": "图片验证未通过，请核对图片后重试",
            "captcha_get_failed": "验证图片获取失败，请刷新图片", "captcha_verify_failed": "图片验证未完成，请重新操作",
            "captcha_session_unavailable": "知乎拒绝了本次请求，且同一会话未提供文字验证图；请稍后重新发起操作",
            "captcha_response_invalid": "验证图片返回格式异常，请手动刷新后重试",
        }.get(category, "知乎账号操作未完成，请稍后重试"))


def _作用域(配置: Any) -> dict[str, Any]:
    # 必须由调用方明确提供 AppID，不借用 ContextVar 或首个机器人。
    appid = 配置.get("__mantou_bot_appid__") if isinstance(配置, dict) else getattr(配置, "机器人AppID", None)
    if not isinstance(appid, str) or not re.fullmatch(r"[0-9]{4,32}", appid):
        raise 知乎账号错误("invalid_scope")
    if not 已配置运行状态数据库(配置):
        raise 知乎账号错误("database_required")
    db = 获取数据库配置(配置)
    fingerprint = hashlib.sha256(json.dumps(db, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    # 在线程开始前固定连接参数，配置切换不能把旧操作写进新数据库。
    names = {"host": "database_host", "port": "database_port", "user": "database_user",
             "password": "database_password", "database": "database_name", "ssl_mode": "database_ssl_mode",
             "ssl_ca": "database_ssl_ca", "connect_timeout": "database_connect_timeout"}
    fixed = {"__mantou_bot_appid__": appid, "database_settings": {names[k]: v for k, v in db.items() if k in names}}
    if isinstance(配置, dict):
        fixed["__mantou_legacy_appids__"] = 配置.get("__mantou_legacy_appids__", ())
    # 登录态、账号锁、资料缓存和停用代次都按数据库共用。请求和临时登录票据仍核对 AppID。
    return {"appid": appid, "database_key": fingerprint, "key": (fingerprint, "shared"), "config": fixed}


def _同作用域(配置: Any, 绑定: dict) -> bool:
    try:
        当前 = _作用域(配置)
        return 当前["key"] == 绑定["key"] and 当前["appid"] == 绑定["appid"]
    except Exception:
        return False


def _锁(绑定: dict) -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    item = _锁表.get(绑定["key"])
    if item is None or item[0] is not loop:
        item = _锁表[绑定["key"]] = (loop, asyncio.Lock())
    return item[1]


def _校验授权(授权校验: Callable[[], bool] | None) -> None:
    if not _服务运行 or not callable(授权校验) or 授权校验() is not True:
        raise PermissionError("账号操作会话已结束")


def _所有者(值: str) -> str:
    if not isinstance(值, str) or not 0 < len(值) <= 2048:
        raise 知乎账号错误("invalid_input")
    return hashlib.sha256(值.encode()).hexdigest()


def _新操作(绑定: dict, owner: str = "") -> object:
    token = object()
    _操作代次[绑定["key"]] = (token, owner)
    return token


def _仍有效(配置: Any, 绑定: dict, token: object, 授权校验) -> bool:
    item = _操作代次.get(绑定["key"])
    return bool(_服务运行 and item and item[0] is token and _同作用域(配置, 绑定) and callable(授权校验) and 授权校验() is True)


def _要求有效(配置, 绑定, token, 授权校验):
    if not _仍有效(配置, 绑定, token, 授权校验):
        raise 知乎账号错误("stale_operation")


async def _收集调用(function, /, *args, **kwargs):
    try:
        return True, await _平台同步调用(function, *args, **kwargs)
    except BaseException as exc:
        return False, exc


async def _调用(function, /, *args, **kwargs):
    # 已发送的同步网络/数据库工作必须收尾，取消后不得再使用其结果。
    # 线程异常先收集为结果，避免取消的 shield 另行打印异常及上下文。
    task = asyncio.create_task(_收集调用(function, *args, **kwargs))
    try:
        ok, value = await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        task.result()
        raise
    if not ok:
        raise value
    return value


def _读原值(绑定: dict) -> str | None:
    value = 读取运行状态值(绑定["config"], _命名空间, _状态键, _不存在)
    return None if value == _不存在 else value


def _头像地址(value: Any) -> str:
    """只展示官方资料给出的知乎 CDN 头像，不接受票据或任意媒体地址。"""
    if not isinstance(value, str) or len(value) > 1024 or not value.isascii():
        return ""
    # 官方默认头像使用固定短标识 da8e974dc；其他图片仍要求原有长散列路径。
    pattern = (r"https://pic(?:[1-5]|x)\.zhimg\.com(?::443)?/"
               r"(?:[0-9]{1,4}/)?(?:da8e974dc|(?:v2-)?[0-9a-f]{16,64})(?:_[A-Za-z0-9]{1,24})?"
               r"\.(?:jpe?g|png|webp|gif)(?:\?source=[0-9a-f]{8})?")
    return value if re.fullmatch(pattern, value, flags=re.I) else ""


def _会员展示文字(value: Any) -> str:
    # expires_day 与 expire.text 都是服务端文案，没有已核实的时间戳单位。
    if (type(value) is not str or not value.strip() or len(value) > 256
            or len(value.encode("utf-8", errors="replace")) > 1024
            or any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value)
            or any(0xD800 <= ord(char) <= 0xDFFF for char in value)):
        return ""
    return value


def _会员类型(value: Any) -> int | None:
    return value if type(value) is int and -(2 ** 31) <= value < 2 ** 31 else None


def _会员类型代码(value: Any) -> str:
    return value if type(value) is str and value in {"guest", "instabook", "svip", "super_svip"} else ""


def _账号字段指纹(fields: dict) -> str:
    return hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _同资料账号(previous: Any, current: dict) -> bool:
    if not isinstance(previous, dict):
        return False
    if not _知乎_app_login__same_account_uid(previous.get("uid"), current.get("uid")):
        return False
    old_numeric = previous.get("user_id")
    return old_numeric is None or old_numeric == current.get("user_id")


def _清洗展示快照(value: Any, fields: Any) -> dict:
    # 展示损坏只清对应字段；快照必须匹配当前账号，不能成为登录或会员凭据。
    if not isinstance(value, dict) or not isinstance(fields, dict):
        return {}
    if (not _同资料账号(value, fields) or type(value.get("user_id")) is not type(fields.get("user_id"))
            or value.get("user_id") != fields.get("user_id")
            or value.get("account_fingerprint") != _账号字段指纹(fields)):
        return {}
    stamp = value.get("checked_at")
    return {
        "uid": fields["uid"], "user_id": fields.get("user_id"),
        "account_fingerprint": _账号字段指纹(fields),
        "avatar_url": _头像地址(value.get("avatar_url")),
        "is_vip": value.get("is_vip") if type(value.get("is_vip")) is bool else None,
        "vip_type": _会员类型(value.get("vip_type")),
        "vip_type_code": _会员类型代码(value.get("vip_type_code")),
        "vip_expires_text": _会员展示文字(value.get("vip_expires_text")),
        "checked_at": stamp if type(stamp) is int and 0 < stamp <= 253402300799 else 0,
    }


def _生成展示快照(old: dict, client, info: dict) -> tuple[dict, dict]:
    fields = _账号字段(client.account_session)
    avatar = _头像地址(info.get("avatar_url"))
    if not avatar and _同资料账号(old.get("account"), fields):
        avatar = _头像地址(old.get("avatar_url"))
    info = {**info, "avatar_url": avatar}
    display = {
        "uid": fields["uid"], "user_id": fields["user_id"],
        "account_fingerprint": _账号字段指纹(fields), "avatar_url": avatar,
        "is_vip": info.get("is_vip"), "vip_type": info.get("vip_type"),
        "vip_type_code": info.get("vip_type_code", ""),
        "vip_expires_text": info.get("vip_expires_text", ""),
        "checked_at": int(time.time()),
    }
    return info, _清洗展示快照(display, fields)


def _展示资料摘要(state: dict, profile_info: dict | None) -> dict:
    display = _清洗展示快照(state.get("profile_display"), state.get("account"))
    # 重新核验后的会员结论可能已变化，不能因旧展示仍不足一分钟就标为当前。
    current = bool(display and isinstance(profile_info, dict)
                   and 0 <= time.time() - display["checked_at"] < 60
                   and all(display[name] == profile_info.get(name, default) for name, default in (
                       ("is_vip", None), ("vip_type", None), ("vip_type_code", ""),
                       ("vip_expires_text", ""))))
    return {
        "available": bool(display), "is_current": current,
        "historical": bool(display) and not current,
        "avatar_url": display.get("avatar_url", ""),
        "is_vip": display.get("is_vip"), "vip_type": display.get("vip_type"),
        "vip_type_code": display.get("vip_type_code", ""),
        "vip_expires_text": display.get("vip_expires_text", ""),
        "checked_at": display.get("checked_at", 0),
    }


def _解析状态(raw: str | None) -> dict:
    if raw is None:
        return {"version": 1, "generation": "", "account": None, "name": "", "avatar_url": "", "profile_display": {}, "enabled": True, "updated_at": 0}
    try:
        state = json.loads(raw)
        if not isinstance(state, dict) or state.get("version") != 1 or not isinstance(state.get("generation"), str):
            raise ValueError()
        account = state.get("account")
        if account is not None:
            if not isinstance(account, dict):
                raise ValueError()
            _账号字段(AccountSession(**account))
        enabled = state.get("enabled", True)
        if type(enabled) is not bool:
            raise ValueError()
        state["enabled"] = enabled
        # 旧账号不含头像时继续保留登录态；异常展示字段不能变成外部媒体请求。
        state["avatar_url"] = _头像地址(state.get("avatar_url")) if account is not None else ""
        state["profile_display"] = _清洗展示快照(state.get("profile_display"), account)
        return state
    except Exception:
        raise 知乎账号错误("state_invalid") from None


async def _读状态(绑定: dict) -> tuple[str | None, dict]:
    raw = await _调用(_读原值, 绑定)
    state = _解析状态(raw)
    if not _服务运行:
        return raw, state
    if _已知原值.get(绑定["key"], _不存在) != raw:
        _失效会员核验(绑定)
        _会员缓存.pop(绑定["key"], None)
        _客户端表.pop(绑定["key"], None)
    _已知原值[绑定["key"]] = raw
    return raw, state


def _账号字段(account: AccountSession) -> dict:
    # 不保存密码、短信验证码、完整响应或设备指纹。
    values = {name: getattr(account, name) for name in (
        "access_token", "refresh_token", "expires_in", "received_at", "verification_present", "uid", "user_id")}
    values["cookies"] = dict(account.cookies)
    if _知乎_app_login__optional_account_uid(values["uid"]) is None:
        raise 知乎账号错误("identity_mismatch", identity_reason="token_identity_invalid")
    numeric = values["user_id"]
    if numeric is not None:
        normalized = _知乎_app_login__optional_account_user_id(numeric)
        if normalized is None:
            raise 知乎账号错误("identity_mismatch", identity_reason="numeric_identity_invalid")
        values["user_id"] = normalized
    return values


def _新客户端() -> ZhihuClient:
    return ZhihuClient(timeout=15, restore_attempts=1)


def _取得客户端(绑定: dict, raw: str | None, state: dict) -> ZhihuClient | None:
    account = state.get("account")
    if not isinstance(account, dict):
        return None
    item = _客户端表.get(绑定["key"])
    if item and item["raw"] == raw:
        return item["client"]
    client = _新客户端()
    client.install_account_session(AccountSession(**account))
    if len(_客户端表) >= 128:
        _客户端表.pop(next(iter(_客户端表)))
    _客户端表[绑定["key"]] = {"raw": raw, "client": client}
    return client


def _核验资料(client: ZhihuClient, profile: dict) -> dict:
    account = client.account_session
    if account is None:
        raise 知乎账号错误("identity_mismatch", identity_reason="account_session_missing")
    if account.is_expired() is True:
        raise 知乎账号错误("identity_mismatch", identity_reason="account_expired")
    if not isinstance(profile, dict):
        raise 知乎账号错误("identity_mismatch", identity_reason="profile_invalid")
    fields = _账号字段(account)
    identity = _知乎_app_login__optional_account_uid(profile.get("id"))
    if identity is None:
        raise 知乎账号错误("identity_mismatch", identity_reason="profile_identity_invalid")
    if not _知乎_app_login__same_account_uid(fields["uid"], identity):
        raise 知乎账号错误("identity_mismatch", identity_reason="string_identity_conflict")
    numeric = profile.get("uid")
    if fields["user_id"] is not None and numeric is not None:
        normalized = _知乎_app_login__optional_account_user_id(numeric)
        if normalized is None:
            raise 知乎账号错误("identity_mismatch", identity_reason="numeric_identity_invalid")
        if normalized != fields["user_id"]:
            raise 知乎账号错误("identity_mismatch", identity_reason="numeric_identity_conflict")
    vip = profile.get("vip_info")
    confirmed = vip.get("is_vip") if isinstance(vip, dict) else None
    # 缺失/数字/字符串不能冒充已确认会员，也不借用 kvip_info。
    is_vip = confirmed if type(confirmed) is bool else None
    entrance = vip.get("entrance") if isinstance(vip, dict) else None
    name = profile.get("name")
    return {"uid": fields["uid"], "user_id": fields["user_id"], "is_vip": is_vip,
            "vip_type": _会员类型(vip.get("vip_type")) if isinstance(vip, dict) else None,
            "vip_expires_text": _会员展示文字(entrance.get("expires_day")) if isinstance(entrance, dict) else "",
            "vip_type_code": "",
            "name": name[:128] if isinstance(name, str) else "",
            "avatar_url": _头像地址(profile.get("avatar_url"))}


async def _提交(配置, 绑定, token, 授权校验, old: str | None, state: dict) -> str:
    new = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(new.encode("utf-8")) > 60000:
        raise 知乎账号错误("state_invalid")
    def write():
        _要求有效(配置, 绑定, token, 授权校验)
        return 比较并更新运行状态值(绑定["config"], _命名空间, {_状态键: old}, {_状态键: new})
    task = asyncio.create_task(_收集调用(write))
    cancelled = False
    try:
        ok, result = await asyncio.shield(task)
        if not ok:
            raise result
    except asyncio.CancelledError:
        cancelled = True
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        ok, result = task.result()
        if not ok:
            result = False
    if result and (cancelled or not _仍有效(配置, 绑定, token, 授权校验)):
        # 取消可能发生在数据库提交中；只回滚本次仍匹配的新值，不能覆盖其他操作。
        def restore():
            return 比较并更新运行状态值(绑定["config"], _命名空间, {_状态键: new},
                                 {} if old is None else {_状态键: old}, 删除=[_状态键] if old is None else [])
        await _调用(restore)
        result = False
    if cancelled:
        raise asyncio.CancelledError()
    if not result:
        raise 知乎账号错误("save_conflict")
    _要求有效(配置, 绑定, token, 授权校验)
    _已知原值[绑定["key"]] = new
    _失效会员核验(绑定)
    _客户端表.pop(绑定["key"], None)
    _会员缓存.pop(绑定["key"], None)
    return new


def _清短会话(绑定: dict, owner: str | None = None, attempt: str = "") -> None:
    now = time.monotonic()
    for key, item in list(_短会话.items()):
        if item["expires"] <= now or (item["scope"] == 绑定["key"] and (owner is None or item["owner"] == owner) and (not attempt or key == attempt)):
            _短会话.pop(key, None)


def _需要登录验证(error: BaseException) -> bool:
    return (isinstance(error, _知乎_app_login_LoginError)
            and type(error.error_code) is int and error.error_code in {120001, 120002, 120005}
            and error.stage in {"auth_digits", "sign_in", "captcha_verify"})


def _登录图片(payload: Any) -> str:
    # 官方 img_base64 只作为本地图片交付，不接收 URL、SVG 或可执行内容。
    import base64
    value = payload.get("img_base64") if isinstance(payload, dict) else None
    if not isinstance(value, str) or len(value) > 1_500_000:
        raise 知乎账号错误("captcha_get_failed")
    value = "".join(value.split())
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, UnicodeError):
        raise 知乎账号错误("captcha_get_failed") from None
    if not raw or len(raw) > 1024 * 1024:
        raise 知乎账号错误("captcha_get_failed")
    mime = ("image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else
            "image/jpeg" if raw.startswith(b"\xff\xd8\xff") else
            "image/gif" if raw.startswith((b"GIF87a", b"GIF89a")) else
            "image/webp" if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP" else "")
    if not mime:
        raise 知乎账号错误("captcha_get_failed")
    return "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")


def _取登录短会话(bound: dict, owner: str, attempt_id: str, raw: str | None) -> dict:
    _清短会话(bound, attempt="__no_match__")
    item = _短会话.get(attempt_id) if isinstance(attempt_id, str) and len(attempt_id) <= 128 else None
    if (not item or item.get("scope") != bound["key"] or item.get("appid") != bound["appid"]
            or item.get("owner") != owner):
        raise 知乎账号错误("attempt_expired")
    if item.get("raw") != raw or item.get("epoch", _服务代次) is not _服务代次:
        _短会话.pop(attempt_id, None)
        raise 知乎账号错误("attempt_expired")
    method = item.get("method", "sms")
    username = item.get("username", item.get("phone"))
    phase = item.get("phase", "sign_in")
    if (method not in {"sms", "password"} or phase not in {"auth_digits", "sign_in"}
            or not isinstance(username, str) or not 0 < len(username) <= 128
            or (method == "password" and phase != "sign_in")
            or (method == "sms" and item.get("phone") != username)):
        _短会话.pop(attempt_id, None)
        raise 知乎账号错误("attempt_expired")
    return item


def _保存登录短会话(bound: dict, owner: str, raw: str | None, client, *, method: str,
                 username: str, phase: str, attempt_id: str = "", item: dict | None = None,
                 rejection: BaseException | None = None, relogin_uid: str = "") -> tuple[str, dict]:
    if item is None:
        _清短会话(bound, owner)
        attempt_id = uuid.uuid4().hex
        if len(_短会话) >= 128:
            _短会话.pop(next(iter(_短会话)))
        item = {"scope": bound["key"], "appid": bound["appid"], "owner": owner, "raw": raw, "client": client,
                "expires": time.monotonic() + 300, "epoch": _服务代次,
                "relogin_uid": relogin_uid}
        _短会话[attempt_id] = item
    elif item.get("relogin_uid", "") != relogin_uid:
        raise 知乎账号错误("attempt_expired")
    item.update(method=method, username=username, phase=phase)
    if _需要登录验证(rejection):
        # 只保留固定诊断字段；异常及其 traceback 可能引用密码或短信码。
        item["captcha_rejection"] = {name: getattr(rejection, name) for name in (
            "stage", "cause_reason", "http_status", "error_code", "business_status")}
    else:
        item.pop("captcha_rejection", None)
    if method == "sms":
        item["phone"] = username
    return attempt_id, item


def _重登录身份(state: dict, value: Any) -> str:
    """重新登录只更新当前保存账号；旧票据在成功提交前始终保留。"""
    if type(value) is not str:
        raise 知乎账号错误("invalid_input")
    if value == "":
        return ""
    if _知乎_app_login__optional_account_uid(value) is None:
        raise 知乎账号错误("invalid_input")
    fields = state.get("account")
    if not isinstance(fields, dict):
        raise 知乎账号错误("not_logged_in")
    uid = fields.get("uid")
    if not _知乎_app_login__same_account_uid(uid, value):
        raise 知乎账号错误("identity_mismatch", identity_reason="string_identity_conflict")
    return uid


def _核对重登录身份(state: dict, expected: str, info: dict) -> None:
    if not expected:
        return
    if not _知乎_app_login__same_account_uid(info.get("uid"), expected):
        raise 知乎账号错误("identity_mismatch", identity_reason="string_identity_conflict")
    previous = state["account"].get("user_id")
    current = info.get("user_id")
    if previous is not None and current is not None and previous != current:
        raise 知乎账号错误("identity_mismatch", identity_reason="numeric_identity_conflict")


async def _核对登录操作(配置, bound: dict, owner: str, token, 授权校验, raw,
                   attempt_id: str = "", item: dict | None = None) -> None:
    _要求有效(配置, bound, token, 授权校验)
    if await _调用(_读原值, bound) != raw:
        if item is not None and _短会话.get(attempt_id) is item:
            _短会话.pop(attempt_id, None)
        raise 知乎账号错误("save_conflict")
    _要求有效(配置, bound, token, 授权校验)
    if item is not None and _取登录短会话(bound, owner, attempt_id, raw) is not item:
        raise 知乎账号错误("attempt_expired")


async def _补充会员展示(配置, bound, owner, token, 授权校验, raw, client, info,
                  attempt_id="", item=None) -> dict:
    if info.get("vip_expires_text"):
        return info
    getter = getattr(client, "get_membership_display", None)
    if not callable(getter):
        return info
    fields = _账号字段(client.account_session)
    fingerprint = _账号字段指纹(fields)
    await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
    def guarded():
        _要求有效(配置, bound, token, 授权校验)
        if _账号字段指纹(_账号字段(client.account_session)) != fingerprint:
            raise 知乎账号错误("identity_mismatch")
        return getter()
    try:
        payload = await _调用(guarded)
    except asyncio.CancelledError:
        raise
    except Exception:
        # 展示补充被拒绝或格式异常不能破坏已成功的 /people/self。
        payload = None
    await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
    if (_账号字段指纹(_账号字段(client.account_session)) != fingerprint
            or not _同资料账号(info, fields)):
        raise 知乎账号错误("identity_mismatch")
    header = payload.get("header") if isinstance(payload, dict) else None
    expire = header.get("expire") if isinstance(header, dict) else None
    text = _会员展示文字(expire.get("text")) if isinstance(expire, dict) else ""
    code = _会员类型代码(header.get("vip_type")) if isinstance(header, dict) else ""
    return {**info, "vip_expires_text": text, "vip_type_code": code}


def _丢弃登录短会话(attempt_id: str, item: dict | None) -> None:
    if item is not None and _短会话.get(attempt_id) is item:
        _短会话.pop(attempt_id, None)


async def _返回登录验证图(配置, bound, owner, token, 授权校验, raw, attempt_id, item, *, initial=False) -> dict:
    await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
    item["captcha_verified"] = False
    if initial:
        item["captcha_checked"] = False
        item["captcha_required"] = False
    if item.get("captcha_checked") is not True:
        def check():
            _要求有效(配置, bound, token, 授权校验)
            return item["client"].check_login_captcha()
        try:
            payload = await _调用(check)
        except asyncio.CancelledError:
            raise
        except 知乎账号错误:
            raise
        except Exception as error:
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
            raise 知乎账号错误("captcha_get_failed", protocol_error=error) from None
        await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
        shown = payload.get("show_captcha") if isinstance(payload, dict) else None
        if type(shown) is not bool:
            raise 知乎账号错误("captcha_response_invalid", protocol_error=_知乎_app_login_LoginError(
                "invalid_response", stage="captcha_check", http_status=200))
        item["captcha_required"] = shown
        if not shown:
            # 无图不改变先前的发码/登录拒绝，也不能替代验证或重发请求。
            diagnostic = item.get("captcha_rejection") or {"stage": "captcha_check", "http_status": 200}
            _丢弃登录短会话(attempt_id, item)
            raise 知乎账号错误("captcha_session_unavailable", protocol_error=_知乎_app_login_LoginError(
                "service_rejected", **diagnostic))
        item["captcha_checked"] = True
    image = ""; fetch_error = None
    def fetch():
        _要求有效(配置, bound, token, 授权校验)
        return item["client"].get_login_captcha()
    try:
        image = _登录图片(await _调用(fetch))
    except asyncio.CancelledError:
        raise
    except 知乎账号错误 as error:
        if error.category != "captcha_get_failed":
            raise
        fetch_error = 知乎账号错误("captcha_response_invalid", protocol_error=_知乎_app_login_LoginError(
            "captcha_response_invalid", stage="captcha_get", http_status=200))
    except Exception as error:
        if isinstance(error, _知乎_app_login_LoginError) and error.error_code == 120001:
            # 官方在此码后重新检查；保留到下一次用户明确刷新，不循环取图。
            item["captcha_checked"] = False
        fetch_error = 知乎账号错误("captcha_get_failed", protocol_error=error)
    await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
    result = {"captcha_required": True, "captcha_image": image, "attempt_id": attempt_id,
              "expires_in": max(0, min(300, int(item["expires"] - time.monotonic() + 0.999))),
              "sms_sent": item.get("sms_sent") is True}
    if fetch_error is not None:
        # 仅供同进程后台投影受控错误；绝不将异常对象放进 JSON 响应。
        result["_captcha_error"] = fetch_error
    return result


@_账号操作
async def 获取知乎登录验证图(配置: Any, 尝试ID: str, 所有者: str = "", 授权校验=None) -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    token = _新操作(bound, owner); item = None
    async with _锁(bound):
        try:
            _要求有效(配置, bound, token, 授权校验)
            raw, _ = await _读状态(bound)
            item = _取登录短会话(bound, owner, 尝试ID, raw)
            if item.get("captcha_required") is not True or item.get("phase") not in {"auth_digits", "sign_in"}:
                raise 知乎账号错误("attempt_expired")
            return await _返回登录验证图(配置, bound, owner, token, 授权校验, raw, 尝试ID, item)
        except asyncio.CancelledError:
            _丢弃登录短会话(尝试ID, item)
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except Exception:
            if not _仍有效(配置, bound, token, 授权校验):
                _丢弃登录短会话(尝试ID, item)
            raise


@_账号操作
async def 校验知乎登录验证图(配置: Any, 尝试ID: str, 输入文字: str, 所有者: str = "", 授权校验=None) -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    if not isinstance(输入文字, str) or not 输入文字.strip() or len(输入文字) > 128 or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in 输入文字):
        raise 知乎账号错误("invalid_input")
    token = _新操作(bound, owner); item = None
    async with _锁(bound):
        try:
            _要求有效(配置, bound, token, 授权校验)
            raw, _ = await _读状态(bound)
            item = _取登录短会话(bound, owner, 尝试ID, raw)
            if item.get("captcha_required") is not True or item.get("phase") not in {"auth_digits", "sign_in"}:
                raise 知乎账号错误("attempt_expired")
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, 尝试ID, item)
            item["captcha_verified"] = False
            def verify():
                _要求有效(配置, bound, token, 授权校验)
                return item["client"].verify_login_captcha(输入文字)
            try:
                payload = await _调用(verify)
                verified = isinstance(payload, dict) and payload.get("success") is True
            except _知乎_app_login_LoginError as error:
                if not _需要登录验证(error):
                    raise
                verified = False
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, 尝试ID, item)
            item["captcha_verified"] = verified
            return {"verified": verified, "attempt_id": 尝试ID}
        except asyncio.CancelledError:
            _丢弃登录短会话(尝试ID, item)
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except 知乎账号错误:
            if not _仍有效(配置, bound, token, 授权校验):
                _丢弃登录短会话(尝试ID, item)
            raise
        except Exception as error:
            if not _仍有效(配置, bound, token, 授权校验):
                _丢弃登录短会话(尝试ID, item)
            raise 知乎账号错误("captcha_verify_failed", protocol_error=error) from None


def _缓存会员(绑定: dict, raw: str, state: dict, client, info: dict, *, checked_at: float | None = None) -> dict:
    fingerprint = hashlib.sha256(json.dumps(_账号字段(client.account_session), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    lease = {**info, "raw": raw, "client": client, "generation": state["generation"], "account_fingerprint": fingerprint,
             "usage_epoch": _使用代次.setdefault(绑定["key"], object()),
             "checked_at": time.monotonic() if checked_at is None else checked_at, "updated_at": int(time.time())}
    _会员缓存[绑定["key"]] = lease
    _会员失败缓存.pop(绑定["key"], None)
    _客户端表[绑定["key"]] = {"raw": raw, "client": client}
    return lease


def _会员仍有效(绑定: dict, raw: str | None, client) -> bool:
    try:
        lease = _会员缓存.get(绑定["key"])
        account = client.account_session if client is not None else None
        fingerprint = hashlib.sha256(json.dumps(_账号字段(account), sort_keys=True, separators=(",", ":")).encode()).hexdigest() if account else ""
        return bool(_服务运行 and lease and lease.get("usage_epoch") is _使用代次.setdefault(绑定["key"], object())
                    and lease["account_fingerprint"] == fingerprint and lease["raw"] == raw and lease["client"] is client and account is not None
                    and account.is_expired() is not True and 0 <= time.monotonic() - lease["checked_at"] < 60)
    except Exception:
        return False

def _知乎账号版本(绑定: dict, state: dict) -> str:
    # 确认操作绑定共用账号所在数据库和登录代次，不向页面返回登录凭据。
    account = state.get("account")
    if not account:
        return ""
    identity = [绑定["key"], state["generation"], account["uid"], state.get("updated_at")]
    return hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()


def _摘要(绑定: dict | None, state: dict, raw: str | None) -> dict:
    fields = state.get("account")
    account = AccountSession(**fields) if isinstance(fields, dict) else None
    expired = account.is_expired() if account else False
    lease = _会员缓存.get(绑定["key"]) if 绑定 else None
    profile_available = bool(lease and _会员仍有效(绑定, raw, lease["client"]))
    available = bool(profile_available and type(lease["is_vip"]) is bool)
    vip = lease["is_vip"] if available else None
    avatar = (_头像地址(lease.get("avatar_url")) if profile_available else "") or _头像地址(state.get("avatar_url"))
    stamp = fields.get("received_at") if isinstance(fields, dict) else None
    lifetime = fields.get("expires_in") if isinstance(fields, dict) else None
    return {"configured": account is not None, "logged_in": account is not None and expired is not True,
            "revision": _知乎账号版本(绑定, state) if 绑定 else "",
            "enabled": account is not None and state.get("enabled", True) is True,
            "user_id": account.user_id if account else None, "uid": account.uid if account else "",
            "name": state.get("name", ""), "username": state.get("name", ""),
            "avatar_url": avatar if account else "",
            "profile_display": _展示资料摘要(state, lease if profile_available else None),
            "vip_status": "vip" if vip is True else "non_vip" if vip is False else "unknown", "auth_status": "expired" if expired else "valid" if account else "empty",
            "vip": {"available": available, "is_vip": vip}, "is_vip": vip,
            "updated_at": state.get("updated_at", 0), "editable": 绑定 is not None,
            "expires_at": stamp + lifetime if stamp is not None and lifetime is not None else None}


async def 获取知乎账号摘要(配置: Any) -> dict:
    try:
        bound = _作用域(配置)
    except 知乎账号错误 as exc:
        if exc.category not in {"invalid_scope", "database_required"}:
            raise
        return _摘要(None, {"account": None}, None)
    raw, state = await _读状态(bound)
    if not _同作用域(配置, bound):
        raise 知乎账号错误("stale_operation")
    return _摘要(bound, state, raw)


@_账号操作
async def 发送知乎验证码(配置: Any, 手机号: str, 所有者: str = "", 授权校验=None, 尝试ID: str = "",
                   重登录UID: str = "") -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    if not isinstance(手机号, str) or not re.fullmatch(r"(?:1[3-9][0-9]{9}|\+[1-9][0-9]{6,18})", 手机号):
        raise 知乎账号错误("invalid_input")
    phone = format_login_phone(手机号); token = _新操作(bound, owner)
    attempt_id = 尝试ID; item = None; admitted = False; admission_deadline = 0.0
    async with _锁(bound):
        try:
            _要求有效(配置, bound, token, 授权校验)
            raw, old = await _读状态(bound)
            relogin_uid = _重登录身份(old, 重登录UID)
            if attempt_id:
                item = _取登录短会话(bound, owner, attempt_id, raw)
                if (item.get("method", "sms") != "sms" or item.get("phone") != phone
                        or item.get("phase") != "auth_digits" or item.get("relogin_uid", "") != relogin_uid):
                    raise 知乎账号错误("attempt_expired")
                if item.get("captcha_verified") is not True:
                    raise 知乎账号错误("captcha_required")
                client = item["client"]
            else:
                client = _新客户端()
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
            def admit():
                nonlocal admitted, admission_deadline
                _要求有效(配置, bound, token, 授权校验)
                # 官方成功、挑战、拒绝和结果未知都保留原 60 秒冷却，不自动重放。
                with _发码锁:
                    now = time.monotonic(); cooldown_key = (owner, bound["appid"])
                    if _发码冷却.get(cooldown_key, 0) > now:
                        raise 知乎账号错误("sms_cooldown")
                    for key, deadline in list(_发码冷却.items()):
                        if deadline <= now:
                            _发码冷却.pop(key, None)
                    if len(_发码冷却) >= 2048:
                        raise 知乎账号错误("sms_cooldown")
                    admission_deadline = now + 60
                    _发码冷却[cooldown_key] = admission_deadline
                _要求有效(配置, bound, token, 授权校验)
                admitted = True
            await _调用(admit)
            if item is None:
                # 官方首次发码先检查 /captcha；与拒绝后的检查分开，不能据后者重发。
                def check():
                    _要求有效(配置, bound, token, 授权校验)
                    return client.check_login_captcha()
                check_payload = await _调用(check)
                await _核对登录操作(配置, bound, owner, token, 授权校验, raw)
                shown = check_payload.get("show_captcha") if isinstance(check_payload, dict) else None
                if type(shown) is not bool:
                    raise _知乎_app_login_LoginError("invalid_response", stage="captcha_check", http_status=200)
                if shown:
                    attempt_id, item = _保存登录短会话(bound, owner, raw, client,
                        method="sms", username=phone, phase="auth_digits", relogin_uid=relogin_uid)
                    item.update(sms_sent=False, captcha_required=True, captcha_checked=True,
                                captcha_verified=False)
                    return await _返回登录验证图(配置, bound, owner, token, 授权校验,
                        raw, attempt_id, item)
            def send():
                _要求有效(配置, bound, token, 授权校验)
                with _发码锁:
                    cooldown_key = (owner, bound["appid"])
                    deadline = _发码冷却.get(cooldown_key, 0)
                    if (deadline > admission_deadline
                            or (cooldown_key not in _发码冷却 and len(_发码冷却) >= 2048)):
                        raise 知乎账号错误("sms_cooldown")
                    # 慢预检不消耗真实发码间隔；更晚准入已接管时旧操作不能提交。
                    _发码冷却[cooldown_key] = max(deadline, time.monotonic() + 60)
                _要求有效(配置, bound, token, 授权校验)
                if item is not None:
                    item["captcha_verified"] = False
                payload = client.request_auth_digits(phone)
                if not isinstance(payload, dict) or payload.get("success") is not True:
                    raise _知乎_app_login_LoginError("invalid_response", stage="auth_digits")
                return payload
            try:
                await _调用(send)
            except _知乎_app_login_LoginError as error:
                if not _需要登录验证(error):
                    raise
                await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
                attempt_id, item = _保存登录短会话(bound, owner, raw, client, method="sms", username=phone,
                                               phase="auth_digits", attempt_id=attempt_id, item=item, rejection=error,
                                               relogin_uid=relogin_uid)
                item["sms_sent"] = False
                return await _返回登录验证图(配置, bound, owner, token, 授权校验, raw, attempt_id, item, initial=True)
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
            attempt_id, item = _保存登录短会话(bound, owner, raw, client, method="sms", username=phone,
                                           phase="sign_in", attempt_id=attempt_id, item=item, relogin_uid=relogin_uid)
            item.update(sms_sent=True, captcha_required=False, captcha_verified=False)
            return {"attempt_id": attempt_id, "expires_in": max(0, min(300, int(item["expires"] - time.monotonic() + 0.999))), "sms_sent": True}
        except asyncio.CancelledError:
            _丢弃登录短会话(attempt_id, item)
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except 知乎账号错误 as error:
            if admitted or not _仍有效(配置, bound, token, 授权校验):
                _丢弃登录短会话(attempt_id, item)
            raise
        except Exception as error:
            _丢弃登录短会话(attempt_id, item)
            raise 知乎账号错误("sms_failed", protocol_error=error) from None


@_账号操作
async def 登录知乎账号(配置: Any, 方法: str, 用户名: str, 密码: str = "", 验证码: str = "",
                   尝试ID: str = "", 所有者: str = "", 授权校验=None, 重登录UID: str = "") -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    if 方法 not in {"sms", "password"} or not isinstance(用户名, str) or not 0 < len(用户名) <= 128:
        raise 知乎账号错误("invalid_input")
    if 方法 == "password" and (not isinstance(密码, str) or not 0 < len(密码) <= 4096):
        raise 知乎账号错误("invalid_input")
    if 方法 == "sms" and (not isinstance(验证码, str) or not re.fullmatch(r"[0-9]{4,8}", 验证码)):
        raise 知乎账号错误("invalid_input")
    token = _新操作(bound, owner); attempt_id = 尝试ID; item = None; submitted = False
    username = format_login_phone(用户名) if 方法 == "sms" else 用户名
    async with _锁(bound):
        try:
            _要求有效(配置, bound, token, 授权校验)
            raw, old = await _读状态(bound)
            relogin_uid = _重登录身份(old, 重登录UID)
            if 方法 == "sms" or attempt_id:
                item = _取登录短会话(bound, owner, attempt_id, raw)
                if (item.get("method", "sms") != 方法 or item.get("username", item.get("phone")) != username
                        or item.get("phase", "sign_in") != "sign_in" or (方法 == "sms" and item.get("sms_sent", True) is not True)
                        or item.get("relogin_uid", "") != relogin_uid):
                    raise 知乎账号错误("attempt_expired")
                if item.get("captcha_required") is True and item.get("captcha_verified") is not True:
                    raise 知乎账号错误("captcha_required")
                client = item["client"]
            else:
                client = _新客户端()
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
            def login():
                nonlocal submitted
                _要求有效(配置, bound, token, 授权校验)
                submitted = True
                if item is not None:
                    item["captcha_verified"] = False
                if 方法 == "sms":
                    client.login_sms(username, 验证码)
                else:
                    client.login_password(username, 密码)
                _要求有效(配置, bound, token, 授权校验)
                return _核验资料(client, client.get_self_profile())
            try:
                info = await _调用(login)
            except _知乎_app_login_LoginError as error:
                if not _需要登录验证(error):
                    raise
                await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
                attempt_id, item = _保存登录短会话(bound, owner, raw, client, method=方法, username=username,
                                               phase="sign_in", attempt_id=attempt_id, item=item, rejection=error,
                                               relogin_uid=relogin_uid)
                # 密码与答案不放入短会话；验证通过后仍须用户重新输入并显式提交。
                item["sms_sent"] = 方法 == "sms"
                return await _返回登录验证图(配置, bound, owner, token, 授权校验, raw, attempt_id, item, initial=True)
            await _核对登录操作(配置, bound, owner, token, 授权校验, raw, attempt_id, item)
            _核对重登录身份(old, relogin_uid, info)
            info = await _补充会员展示(配置, bound, owner, token, 授权校验, raw, client, info, attempt_id, item)
            info, display = _生成展示快照(old, client, info)
            state = {"version": 1, "generation": uuid.uuid4().hex, "account": _账号字段(client.account_session),
                     "name": info["name"], "avatar_url": info["avatar_url"],
                     "profile_display": display,
                     "enabled": old.get("enabled", True), "updated_at": int(time.time())}
            new = await _提交(配置, bound, token, 授权校验, raw, state)
            _缓存会员(bound, new, state, client, info)
            _清短会话(bound)
            return _摘要(bound, state, new)
        except asyncio.CancelledError:
            _丢弃登录短会话(attempt_id, item)
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except 知乎账号错误:
            if submitted or not _仍有效(配置, bound, token, 授权校验):
                _丢弃登录短会话(attempt_id, item)
            raise
        except Exception as error:
            _丢弃登录短会话(attempt_id, item)
            raise 知乎账号错误("login_failed", protocol_error=error) from None


@_账号操作
async def 刷新知乎账号(配置: Any, 授权校验=None) -> dict:
    bound = _作用域(配置); _校验授权(授权校验); token = _新操作(bound)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, old = await _读状态(bound)
        if not old.get("account"):
            raise 知乎账号错误("not_logged_in")
        # 刷新使用独立客户端；失败、取消不能替换仍在使用的原 Token。
        client = _新客户端(); client.install_account_session(AccountSession(**old["account"]))
        def refresh():
            _要求有效(配置, bound, token, 授权校验)
            client.refresh_login()
            _要求有效(配置, bound, token, 授权校验)
            info = _核验资料(client, client.get_self_profile())
            if info["uid"].casefold() != old["account"]["uid"].casefold():
                raise 知乎账号错误("identity_mismatch")
            return info
        try:
            info = await _调用(refresh)
            _要求有效(配置, bound, token, 授权校验)
            _核对重登录身份(old, old["account"]["uid"], info)
            info = await _补充会员展示(配置, bound, "", token, 授权校验, raw, client, info)
            info, display = _生成展示快照(old, client, info)
            state = {"version": 1, "generation": uuid.uuid4().hex, "account": _账号字段(client.account_session),
                     "name": info["name"], "avatar_url": info["avatar_url"],
                     "profile_display": display,
                     "enabled": old.get("enabled", True), "updated_at": int(time.time())}
            new = await _提交(配置, bound, token, 授权校验, raw, state)
            _缓存会员(bound, new, state, client, info)
            _清短会话(bound)
            return _摘要(bound, state, new)
        except asyncio.CancelledError:
            raise
        except 知乎账号错误:
            raise
        except Exception as error:
            raise 知乎账号错误("refresh_failed", protocol_error=error) from None


@_账号操作
async def 删除知乎账号(配置: Any, *, 期望版本: str, 授权校验=None) -> dict:
    bound = _作用域(配置)
    _校验授权(授权校验)
    async with _锁(bound):
        raw, old = await _读状态(bound)
        _校验授权(授权校验)
        if not _同作用域(配置, bound) or not 期望版本 or 期望版本 != _知乎账号版本(bound, old):
            raise 知乎账号错误("save_conflict")
        token = _新操作(bound)
        _使用代次[bound["key"]] = object()
        _失效会员核验(bound)
        _清短会话(bound)
        state = {"version": 1, "generation": uuid.uuid4().hex, "account": None, "name": "", "avatar_url": "", "profile_display": {}, "enabled": True, "updated_at": int(time.time())}
        new = await _提交(配置, bound, token, 授权校验, raw, state)
        return _摘要(bound, state, new)


@_账号操作
async def 设置知乎账号启用(配置: Any, 启用: bool, 授权校验=None) -> dict:
    if type(启用) is not bool:
        raise 知乎账号错误("invalid_input")
    bound = _作用域(配置); _校验授权(授权校验); token = _新操作(bound)
    # 切换先让当前阅读快照失效；不删除账号，也不提交任何远端请求。
    # 此代次不随取消删除，防止排队前的资料请求在取消后回填旧授权。
    _使用代次[bound["key"]] = object()
    _失效会员核验(bound)
    _清短会话(bound); _会员缓存.pop(bound["key"], None)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, old = await _读状态(bound)
        if not old.get("account"):
            raise 知乎账号错误("not_logged_in")
        if old.get("enabled", True) is 启用:
            return _摘要(bound, old, raw)
        state = {**old, "generation": uuid.uuid4().hex, "enabled": 启用}
        new = await _提交(配置, bound, token, 授权校验, raw, state)
        return _摘要(bound, state, new)


async def 取消知乎登录(配置: Any, 所有者: str = "", 尝试ID: str = "", 授权校验=None) -> None:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    current = _操作代次.get(bound["key"])
    if current and current[1] == owner:
        _操作代次.pop(bound["key"], None)
    _清短会话(bound, owner, 尝试ID)
    # 等待已发送请求的受限收尾，旧结果的 guard 已先失效。
    async with _锁(bound):
        _校验授权(授权校验)
        if not _同作用域(配置, bound):
            raise 知乎账号错误("stale_operation")


def _失效会员核验(bound: dict) -> None:
    _会员缓存.pop(bound["key"], None)
    _会员失败缓存.pop(bound["key"], None)
    item = _会员核验中.get(bound["key"])
    if item is not None:
        item["invalidated"] = True
        task = item.get("task")
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()


def _会员身份仍有效(config, bound: dict, item: dict) -> bool:
    """身份检查不读取会员TTL，不据过期授权发出正文。"""
    try:
        if (not _服务运行 or _服务代次 is not item["epoch"] or item.get("invalidated")
                or not _同作用域(config, bound)
                or _使用代次.get(bound["key"]) is not item["usage_epoch"]
                or _已知原值.get(bound["key"], _不存在) != item.get("raw", item["known"])):
            return False
        client = item.get("client")
        if client is None:
            return True
        current = _客户端表.get(bound["key"])
        return bool(current and current["raw"] == item["raw"] and current["client"] is client
                    and _账号字段指纹(_账号字段(client.account_session)) == item["fingerprint"])
    except Exception:
        return False


def _会员失败诊断(error: Exception) -> dict:
    fixed = _固定错误("vip_check", error)
    diagnostic = {name: getattr(fixed, name) for name in (
        "stage", "category", "http_status", "code", "request_stage",
        "source_error_type", "business_status")}
    identity_reason = getattr(error, "protocol_reason", "")
    if (getattr(error, "category", None) == "identity_mismatch" and identity_reason in {
            "account_session_missing", "account_expired", "profile_invalid",
            "token_identity_invalid", "profile_identity_invalid", "string_identity_conflict",
            "numeric_identity_invalid", "numeric_identity_conflict"}):
        diagnostic.update(request_stage="identity_check", identity_reason=identity_reason)
    return diagnostic


def _会员失败结果(category: str, *, stage: str = "vip_check") -> dict:
    return {"snapshot": None, "diagnostic": _会员失败诊断(知乎小说错误(stage, category))}


def _会员绑定标识(item: dict) -> tuple:
    raw = item.get("raw", item["known"])
    raw_digest = hashlib.sha256(raw.encode("utf-8")).hexdigest() if isinstance(raw, str) else None
    return (item["epoch"], item["usage_epoch"], raw_digest,
            item.get("generation"), id(item.get("client")), item.get("fingerprint"))


def _会员核验完成(task, bound: dict, item: dict) -> None:
    _在途操作.discard(task)
    # Task在第一次调度前被取消时不会进入协程finally，也必须释放自己的槽。
    if _会员核验中.get(bound["key"]) is item and item.get("task") is task:
        _会员核验中.pop(bound["key"], None)


def _保存会员失败(bound: dict, item: dict, diagnostic: dict) -> None:
    now = time.monotonic()
    for key, previous in list(_会员失败缓存.items()):
        if previous["until"] <= now:
            _会员失败缓存.pop(key, None)
    if bound["key"] not in _会员失败缓存 and len(_会员失败缓存) >= 128:
        _会员失败缓存.pop(next(iter(_会员失败缓存)))
    # 只保存简单诊断，不保存异常、堆栈、响应或登录票据。
    _会员失败缓存[bound["key"]] = {
        "binding": _会员绑定标识(item), "diagnostic": dict(diagnostic), "until": now + 5,
    }


def _生成会员快照(config, bound: dict, item: dict, lease: dict) -> dict:
    client, raw = item["client"], item["raw"]
    is_vip = lease["is_vip"]
    identity = (bound["database_key"], bound["appid"], lease["uid"], lease["user_id"], lease["generation"])

    def is_identity_current():
        return _会员身份仍有效(config, bound, item)

    def is_current():
        current = _会员缓存.get(bound["key"])
        return bool(is_identity_current() and current and current["is_vip"] is is_vip
                    and current["generation"] == lease["generation"]
                    and current["account_fingerprint"] == item["fingerprint"]
                    and _会员仍有效(bound, raw, client))

    return {"client": client, "identity": identity, "is_vip": is_vip,
            "is_identity_current": is_identity_current, "is_current": is_current,
            "appid": bound["appid"], "database_key": bound["database_key"], "uid": lease["uid"],
            "user_id": lease["user_id"], "account_generation": lease["generation"],
            "account_fingerprint": item["fingerprint"]}


async def _读取会员核验原值(config, bound: dict, item: dict) -> str | None:
    # 读库也不持账号锁；迟到的读不能覆盖本进程已确认的新状态。
    raw = await _调用(_读原值, bound)
    async with _锁(bound):
        if not _会员身份仍有效(config, bound, item):
            raise 知乎小说错误("scope", "account_changed")
        if "raw" in item and raw != item["raw"]:
            _已知原值[bound["key"]] = raw
            _会员缓存.pop(bound["key"], None)
            _客户端表.pop(bound["key"], None)
            _会员失败缓存.pop(bound["key"], None)
            raise 知乎小说错误("scope", "account_changed")
    return raw


async def _执行会员核验(config, bound: dict, item: dict) -> dict:
    try:
        raw = await _读取会员核验原值(config, bound, item)
        state = _解析状态(raw)
        async with _锁(bound):
            if not _会员身份仍有效(config, bound, item):
                return _会员失败结果("account_changed", stage="scope")
            if _已知原值.get(bound["key"], _不存在) != raw:
                _会员缓存.pop(bound["key"], None)
                _客户端表.pop(bound["key"], None)
                _会员失败缓存.pop(bound["key"], None)
            _已知原值[bound["key"]] = raw
            item["raw"] = raw
            if state.get("account") is None:
                _会员缓存.pop(bound["key"], None)
                return {"snapshot": None, "no_account": {
                    "bound": bound,
                    "identity": {name: item[name] for name in ("epoch", "usage_epoch", "known", "raw")},
                }}
            if state.get("enabled", True) is not True:
                _会员缓存.pop(bound["key"], None)
                return {"snapshot": None, "unavailable": "account_disabled"}
            client = _取得客户端(bound, raw, state)
            item.update(client=client, generation=state["generation"],
                        fingerprint=_账号字段指纹(_账号字段(client.account_session)))
            if client.account_session.is_expired() is True:
                return _会员失败结果("access_token_expired")
            failure = _会员失败缓存.get(bound["key"])
            if failure and failure["binding"] == _会员绑定标识(item) and time.monotonic() < failure["until"]:
                return {"snapshot": None, "diagnostic": dict(failure["diagnostic"])}
            if _会员仍有效(bound, raw, client):
                lease = _会员缓存[bound["key"]]
                if type(lease["is_vip"]) is bool:
                    return {"lease": lease}

        info = None
        diagnostic = None
        checked_at = 0.0
        for attempt in range(2):
            def fetch():
                if not _会员身份仍有效(config, bound, item):
                    raise 知乎小说错误("scope", "account_changed")
                profile = client.get_self_profile()
                verified = _核验资料(client, profile)
                return verified, time.monotonic()
            try:
                info, checked_at = await _调用(fetch)
                break
            except asyncio.CancelledError:
                raise
            except Exception as error:
                diagnostic = _会员失败诊断(error)
                retry = (attempt == 0 and isinstance(error, LoginError)
                         and error.stage == "self_get"
                         and error.reason in {"self_profile_timeout", "self_profile_disconnected"})
            if not retry:
                break
            # 仅同账号明确瞬时self GET补试一次，不刷新票据、不重放正文。
            await _读取会员核验原值(config, bound, item)

        await _读取会员核验原值(config, bound, item)
        async with _锁(bound):
            if not _会员身份仍有效(config, bound, item):
                return _会员失败结果("account_changed", stage="scope")
            if info is None:
                _会员缓存.pop(bound["key"], None)
                _保存会员失败(bound, item, diagnostic)
                return {"snapshot": None, "diagnostic": diagnostic}
            if info.get("is_vip") is None:
                diagnostic = _会员失败结果("vip_status_unknown")["diagnostic"]
                _会员缓存.pop(bound["key"], None)
                _保存会员失败(bound, item, diagnostic)
                return {"snapshot": None, "diagnostic": diagnostic}
            if not 0 <= time.monotonic() - checked_at < 60:
                return _会员失败结果("authorization_expired")
            lease = _缓存会员(bound, raw, state, client, info, checked_at=checked_at)
            return {"lease": lease}
    except asyncio.CancelledError:
        raise
    except Exception as error:
        diagnostic = _会员失败诊断(error)
        async with _锁(bound):
            if _会员身份仍有效(config, bound, item) and diagnostic["stage"] != "scope":
                _会员缓存.pop(bound["key"], None)
                _保存会员失败(bound, item, diagnostic)
        return {"snapshot": None, "diagnostic": diagnostic}
    finally:
        # 同事件循环内无await地清除本条；失效Task须完成在途收尾才释放槽。
        if _会员核验中.get(bound["key"]) is item:
            _会员核验中.pop(bound["key"], None)


@_账号读取
async def 获取知乎VIP登录态(配置: Any, *, _严格: bool = False, _预期快照: dict | None = None,
                       _无账号绑定: dict | None = None, _允许非VIP: bool = False) -> dict | None:
    try:
        bound = _作用域(配置)
        epoch = _服务代次
        usage_epoch = _使用代次.setdefault(bound["key"], object())
        expected_guard = _预期快照.get("is_identity_current") if isinstance(_预期快照, dict) else None
        if callable(expected_guard) and expected_guard() is not True:
            raise 知乎小说错误("scope", "account_changed")
        while True:
            async with _锁(bound):
                if (not _服务运行 or _服务代次 is not epoch or not _同作用域(配置, bound)
                        or _使用代次.get(bound["key"]) is not usage_epoch):
                    raise 知乎小说错误("scope", "account_changed")
                item = _会员核验中.get(bound["key"])
                drain = bool(item and (item.get("invalidated") or item["epoch"] is not epoch
                                      or item["usage_epoch"] is not usage_epoch))
                if item is None:
                    item = {"epoch": epoch, "usage_epoch": usage_epoch,
                            "known": _已知原值.get(bound["key"], _不存在)}
                    task = asyncio.create_task(_执行会员核验(配置, bound, item))
                    item["task"] = task
                    _会员核验中[bound["key"]] = item
                    # 创建后立即注册，停止服务不能漏掉尚未首次调度的Task。
                    _在途操作.add(task)
                    task.add_done_callback(lambda finished, entry=item: _会员核验完成(finished, bound, entry))
                task = item["task"]
            try:
                result = await asyncio.shield(task)
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling():
                    raise
                if not drain:
                    raise 知乎小说错误("scope", "account_changed") from None
                continue
            if drain:
                continue
            break
        if (not _服务运行 or _服务代次 is not epoch or not _同作用域(配置, bound)
                or _使用代次.get(bound["key"]) is not usage_epoch
                or (callable(expected_guard) and expected_guard() is not True)):
            raise 知乎小说错误("scope", "account_changed")
        diagnostic = result.get("diagnostic")
        if diagnostic is not None:
            if _严格:
                raise 知乎小说错误(**diagnostic) from None
            return None
        # 共用一次账号核验，每位等待者的下载守卫仍绑定发起请求的配置和 AppID。
        lease = result.get("lease")
        snapshot = _生成会员快照(配置, bound, item, lease) if lease else None
        # 默认调用仍只提供 VIP 授权；仅正文分流显式接收已核验的非会员快照。
        if snapshot is not None and snapshot.get("is_vip") is not True:
            if not (_允许非VIP is True and snapshot.get("is_vip") is False):
                if _严格:
                    raise 知乎小说错误("vip_check", "vip_required")
                return None
        if snapshot is None:
            unavailable = result.get("unavailable")
            if _严格 and unavailable in {"account_disabled", "vip_required"}:
                raise 知乎小说错误("vip_check", unavailable)
            if _无账号绑定 is not None:
                binding = result.get("no_account")
                if not isinstance(binding, dict):
                    raise 知乎小说错误("vip_check", "account_session_required")
                _无账号绑定.update(binding, bound=bound)
        if isinstance(_预期快照, dict):
            if snapshot is None:
                raise 知乎小说错误("vip_check", "vip_required")
            if (snapshot["identity"] != _预期快照.get("identity")
                    or snapshot["client"] is not _预期快照.get("client")
                    or snapshot["account_fingerprint"] != _预期快照.get("account_fingerprint")):
                raise 知乎小说错误("scope", "account_changed")
        return snapshot
    except asyncio.CancelledError:
        raise
    except Exception as error:
        if _严格:
            raise _固定错误("vip_check", error) from None
        return None


async def 校验知乎VIP登录态(snapshot: dict, 配置: Any) -> bool:
    if not isinstance(snapshot, dict) or snapshot.get("is_vip") is not True:
        return False
    current = await 获取知乎VIP登录态(配置, _严格=True, _预期快照=snapshot)
    return bool(current and current["identity"] == snapshot.get("identity") and current["client"] is snapshot.get("client")
                and current["account_fingerprint"] == snapshot.get("account_fingerprint")
                and callable(snapshot.get("is_current")) and snapshot["is_current"]())


async def 停止知乎账号服务() -> None:
    global _服务运行, _服务代次, _停止句柄, _等待启动
    current = asyncio.current_task()
    if _停止句柄 is not None and _停止句柄 is not current and not _停止句柄.done():
        pending = _停止句柄
        _等待启动 = False
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                continue
        return
    _停止句柄 = current
    _等待启动 = False
    _服务运行 = False
    _服务代次 = object()
    await _停止知乎分享预取()
    _丢弃知乎公开游客会话()
    _操作代次.clear()
    _短会话.clear()
    _会员缓存.clear()
    _会员失败缓存.clear()
    tasks = [task for task in list(_在途操作) if task is not current and not task.done()]
    for task in tasks:
        task.cancel()
    if tasks:
        pending = asyncio.ensure_future(asyncio.gather(*tasks, return_exceptions=True))
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                continue
    _客户端表.clear()
    _会员核验中.clear()
    _已知原值.clear()
    _锁表.clear()
    _停止句柄 = None
    if _等待启动:
        _等待启动 = False
        _服务代次 = object()
        _服务运行 = True
        _启动知乎分享预取()


# ===== 公开分享链接匿名转换 =====

import ssl as _知乎分享_ssl
from concurrent.futures import ThreadPoolExecutor as _知乎分享_线程池, wait as _知乎分享_等待, FIRST_COMPLETED as _知乎分享_首次完成
from datetime import datetime as _知乎分享_datetime

_知乎分享代理源 = (
    "https://api.proxora.io/api/tools/free-proxies?country=cn&protocol=http&https=true&checked_within=60&sort=score&per_page=50",
    "https://proxylist.geonode.com/api/proxy-list?limit=50&page=1&sort_by=lastChecked&sort_type=desc&country=CN&protocols=http%2Chttps",
    "https://api.github.com/repos/proxifly/free-proxy-list/contents/proxies/countries/CN/data.txt",
    "https://api.github.com/repos/TheSpeedX/PROXY-List/contents/http.txt",
)
_知乎分享代理状态 = globals().get("_知乎分享代理状态", {
    "lock": threading.RLock(), "candidates": [], "checked_at": 0.0, "bad": {}, "good": {}, "used": {},
})
_知乎分享代理状态.setdefault("used", {})
with _知乎分享代理状态["lock"]:
    for _代理字段, _代理初值 in (
        ("condition", threading.Condition(_知乎分享代理状态["lock"])),
        ("current", None), ("current_until", 0.0), ("busy", False), ("lease", None),
        ("active", False), ("epoch", object()), ("worker", None), ("stop_event", None),
        ("probing", set()), ("probed", {}), ("next_fetch_at", 0.0),
    ):
        _知乎分享代理状态.setdefault(_代理字段, _代理初值)
del _代理字段, _代理初值
with _知乎分享代理状态["condition"]:
    if _知乎分享代理状态.get("source_revision") != _知乎分享代理源:
        _知乎分享代理状态.update(
            source_revision=_知乎分享代理源, candidates=[], good={}, checked_at=0.0,
            next_fetch_at=0.0)
        _知乎分享代理状态["condition"].notify_all()


def _知乎分享代理地址(value: str) -> tuple[str, int] | None:
    if type(value) is not str or len(value) > 80:
        return None
    raw = value.strip()
    if raw.startswith("http://"):
        raw = raw[7:]
    if not re.fullmatch(r"[0-9.]+:[0-9]{1,5}", raw):
        return None
    host, port = raw.rsplit(":", 1)
    try:
        address = _知乎_http_session_ipaddress.IPv4Address(host)
        number = int(port)
    except ValueError:
        return None
    return ((str(address), number) if address.is_global and not address.is_multicast
            and not address.is_reserved and 1 <= number <= 65535 else None)


def _知乎分享代理停用(node: tuple[str, int]) -> None:
    state = _知乎分享代理状态
    with state["condition"]:
        state["good"].pop(node, None)
        if state["current"] == node and not state["busy"]:
            state["current"], state["current_until"] = None, 0.0
        bad = state["bad"]
        bad[node] = time.monotonic() + 600
        while len(bad) > 512:
            bad.pop(next(iter(bad)))
        _知乎分享整理预取(state, time.monotonic())
        state["condition"].notify_all()


def _知乎分享有限读取(response: Any, deadline: float, limit: int, sock: Any = None) -> bytes:
    chunks = []
    total = 0
    reader = getattr(response, "read1", None) or response.read
    if sock is None:
        sock = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("share_response_timeout")
        if sock is not None and getattr(sock, "fileno", lambda: 0)() >= 0:
            sock.settimeout(remaining)
        part = reader(min(65536, limit + 1 - total))
        if not part:
            return b"".join(chunks)
        total += len(part)
        if total > limit:
            raise _知乎_client__ResponseTooLarge(http_status=getattr(response, "status", None))
        chunks.append(part)


def _知乎分享代理请求(node: tuple[str, int], path: str, data: bytes | None,
                    headers: Any, timeout: float, *, 公开上下文: Any = None,
                    _预取校验=None) -> tuple[int, bytes]:
    """HTTP CONNECT 后核验官方 TLS；代理只看到连接目标，不能改为任意请求地址。"""
    if path not in {"/", "/kmap/share_restore"}:
        raise ValueError("invalid_share_path")
    fields = tuple(headers.items())
    if path == "/kmap/share_restore":
        if not isinstance(公开上下文, _知乎公开请求上下文):
            raise ValueError("public_guest_context_required")
        公开上下文._校验已准备换票(data, headers)
    elif any(name.lower() in {"authorization", "cookie", "proxy-authorization"} for name, _ in fields):
        raise ValueError("share_credentials_forbidden")
    connection = _知乎_client_http.client.HTTPSConnection(
        node[0], node[1], timeout=timeout, context=_知乎分享_ssl.create_default_context())
    connection.set_tunnel("api.zhihu.com", 443)
    deadline = time.monotonic() + timeout
    try:
        if _预取校验 is not None and _预取校验() is not True:
            raise RuntimeError("share_prefetch_stopped")
        connection.connect()
        if _预取校验 is not None and _预取校验() is not True:
            raise RuntimeError("share_prefetch_stopped")
        connection.sock.settimeout(max(0.001, deadline - time.monotonic()))
        connection.putrequest("POST" if data is not None else "GET", path, skip_accept_encoding=True)
        framing = {"host", "content-length", "transfer-encoding", "connection", "proxy-connection"}
        for name, value in fields:
            if name.lower() not in framing:
                connection.putheader(name, value)
        if data is not None:
            connection.putheader("Content-Length", str(len(data)))
        connection.putheader("Connection", "close")
        connection.endheaders(data)
        connection.sock.settimeout(max(0.001, deadline - time.monotonic()))
        response = connection.getresponse()
        status = response.status
        length = response.getheader("Content-Length")
        if length is not None and length.isascii() and length.isdecimal() and int(length) > 1024 * 1024:
            raise _知乎_client__ResponseTooLarge(http_status=status)
        body = _知乎分享有限读取(response, deadline, 1024 * 1024, connection.sock)
        return status, body
    finally:
        connection.close()


def _知乎分享代理预检(node: tuple[str, int], timeout: float, *, _预取校验=None) -> bool:
    try:
        status, _ = _知乎分享代理请求(
            node, "/", None, {"Accept": "application/json"}, timeout, _预取校验=_预取校验)
        # 根路径404仅证明已连接官方服务；最终换票仍以它自己的响应为准。
        return 200 <= status < 500 and status not in {401, 403, 407, 429}
    except Exception:
        return False


def _知乎分享解析代理源(source: str, raw: bytes) -> list[tuple[str, int]]:
    """供应方在线率仅用于筛选；进入换票前仍须实际连接官方服务。"""
    text = raw.decode("utf-8", "strict")
    if source.startswith("https://api.proxora.io/"):
        payload = _知乎_client_json.loads(text)
        rows = payload.get("items") if isinstance(payload, dict) else None
        kind = "proxora"
    elif source.startswith("https://proxylist.geonode.com/"):
        payload = _知乎_client_json.loads(text)
        rows = payload.get("data") if isinstance(payload, dict) else None
        kind = "geonode"
    else:
        rows, kind = text.splitlines(), "lines"
    if not isinstance(rows, list):
        return []
    candidates = []
    now = time.time()
    for row in rows:
        if kind == "lines":
            node = _知乎分享代理地址(row)
        else:
            if not isinstance(row, dict):
                continue
            if kind == "proxora":
                if (row.get("protocol") != "http" or row.get("https") is not True
                        or row.get("country_code") != "CN"):
                    continue
                try:
                    stamps = []
                    for key in ("last_checked_at", "last_alive_at"):
                        value = row.get(key)
                        checked = _知乎分享_datetime.fromisoformat(value.replace("Z", "+00:00"))
                        if checked.tzinfo is None:
                            break
                        stamps.append(checked.timestamp())
                    if len(stamps) != 2 or any(not -300 <= now - value <= 3600 for value in stamps):
                        continue
                    stamp = stamps[0]
                except (AttributeError, TypeError, ValueError, OverflowError):
                    continue
                host = row.get("host")
            else:
                protocols = row.get("protocols")
                if (row.get("country") != "CN" or not isinstance(protocols, list)
                        or not any(value in ("http", "https") for value in protocols)):
                    continue
                stamp = row.get("lastChecked")
                if type(stamp) is not int:
                    continue
                host = row.get("ip")
            if not -300 <= now - stamp <= 3600:
                continue
            port = row.get("port")
            if type(host) is not str or type(port) not in (int, str):
                continue
            node = _知乎分享代理地址(f"{host}:{port}")
        if node is not None and node not in candidates:
            candidates.append(node)
            if len(candidates) >= 64:
                break
    return candidates


def _知乎分享读取代理源(source: str, deadline: float, *, _预取校验=None) -> list[tuple[str, int]]:
    candidates = []
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return candidates
    try:
        opener = _知乎_client_urllib.request.build_opener(
            _知乎_client_urllib.request.ProxyHandler({}), _知乎_client__NoRedirect())
        accept = ("application/vnd.github.raw+json" if source.startswith("https://api.github.com/")
                  else "application/json")
        request = _知乎_client_urllib.request.Request(source, headers={
            "Accept": accept, "User-Agent": "MantouBot-public-proxy-list"})
        if _预取校验 is not None and _预取校验() is not True:
            return []
        with opener.open(request, timeout=min(8, remaining)) as response:
            if response.status != 200:
                return candidates
            raw = _知乎分享有限读取(response, deadline, 512 * 1024)
        candidates = _知乎分享解析代理源(source, raw)
    except Exception:
        return []
    return candidates


def _知乎分享整理预取(state: dict, now: float) -> None:
    """只在 condition 内整理已完成的预检，不在锁内执行任何网络操作。"""
    state["bad"] = {node: until for node, until in state["bad"].items() if until > now}
    state["probed"] = {node: until for node, until in state["probed"].items() if until > now}
    state["good"] = {
        node: until for node, until in state["good"].items()
        if until > now and node not in state["bad"] and node not in state["used"]
        and node != state["current"]
    }
    if not state["busy"] and (
            state["current_until"] <= now or state["current"] in state["bad"]
            or state["current"] in state["used"]):
        state["current"], state["current_until"] = None, 0.0
    if state["current"] is None and not state["busy"] and state["good"]:
        node = next(iter(state["good"]))
        state["current"], state["current_until"] = node, state["good"].pop(node)
    while len(state["good"]) > 5:
        state["good"].pop(next(reversed(state["good"])))
    while len(state["probed"]) > 1024:
        state["probed"].pop(next(iter(state["probed"])))


def _知乎分享预取有效(state: dict, epoch: object, stopped: threading.Event) -> bool:
    return bool(state["active"] and state["epoch"] is epoch and not stopped.is_set())


def _知乎分享执行预取任务(state: dict, epoch: object, stopped: threading.Event,
                        kind: str, item: Any):
    """在线程真正执行及联网前核对代次，停止后的排队工作不得再发请求。"""
    def is_current():
        with state["condition"]:
            return _知乎分享预取有效(state, epoch, stopped)
    if not is_current():
        return [] if kind == "source" else (False, time.monotonic())
    if kind == "source":
        return _知乎分享读取代理源(
            item, time.monotonic() + 12, _预取校验=is_current)
    checked = _知乎分享代理预检(item, 5, _预取校验=is_current)
    return checked, time.monotonic()


def _知乎分享代理候选(deadline: float) -> list[tuple[str, int]]:
    """兼容内部查询；这里只返回缓存，发现和预检全部由后台补池。"""
    state = _知乎分享代理状态
    with state["condition"]:
        _知乎分享整理预取(state, time.monotonic())
        return list(dict.fromkeys(
            ([state["current"]] if state["current"] is not None and not state["busy"] else [])
            + list(state["good"])))


def _知乎分享预取循环(state: dict, epoch: object, stopped: threading.Event) -> None:
    pool = _知乎分享_线程池(max_workers=4, thread_name_prefix="zhihu-share-prefetch")
    pending = {}
    sources = []
    round_added = 0
    backoff = 5.0
    try:
        while True:
            jobs = []
            with state["condition"]:
                if not _知乎分享预取有效(state, epoch, stopped):
                    break
                now = time.monotonic()
                _知乎分享整理预取(state, now)
                cached = int(state["current"] is not None) + len(state["good"])
                probing = sum(kind == "probe" for kind, item in pending.values())
                deficit = max(0, 6 - cached - probing)
                while deficit and len(pending) + len(jobs) < 4 and state["candidates"]:
                    node = state["candidates"].pop(0)
                    if (node in state["used"] or node in state["bad"] or node in state["good"]
                            or node == state["current"] or node in state["probing"]
                            or node in state["probed"]):
                        continue
                    state["probing"].add(node)
                    state["probed"][node] = now + 600
                    jobs.append(("probe", node))
                    deficit -= 1
                reserved = cached + probing + sum(kind == "probe" for kind, item in jobs)
                source_pending = any(kind == "source" for kind, item in pending.values())
                if (reserved < 6 and not sources and not source_pending
                        and not state["candidates"] and now >= state["next_fetch_at"]):
                    sources = list(_知乎分享代理源)
                    round_added = 0
                    state["checked_at"] = now
                    state["next_fetch_at"] = now + 15
                while sources and reserved < 6 and len(pending) + len(jobs) < 4:
                    jobs.append(("source", sources.pop(0)))
                # 满额时不继续取源；当前已发出的读源请求正常收尾。
                if reserved >= 6:
                    sources.clear()
            # 网络任务提交和关闭执行器均在 state 锁外。
            for kind, item in jobs:
                if stopped.is_set():
                    break
                future = pool.submit(
                    _知乎分享执行预取任务, state, epoch, stopped, kind, item)
                pending[future] = (kind, item)
            if pending:
                done, _ = _知乎分享_等待(
                    tuple(pending), timeout=0.25, return_when=_知乎分享_首次完成)
                for future in done:
                    kind, item = pending.pop(future)
                    try:
                        value = future.result()
                    except Exception:
                        value = [] if kind == "source" else (False, time.monotonic())
                    if kind == "probe":
                        value, checked_at = value
                    with state["condition"]:
                        if not _知乎分享预取有效(state, epoch, stopped):
                            continue
                        now = time.monotonic()
                        _知乎分享整理预取(state, now)
                        if kind == "source":
                            existing = set(state["candidates"])
                            for node in value:
                                if (node not in existing and node not in state["used"]
                                        and node not in state["bad"] and node not in state["probed"]
                                        and node not in state["probing"] and node not in state["good"]
                                        and node != state["current"] and len(state["candidates"]) < 128):
                                    state["candidates"].append(node)
                                    existing.add(node)
                                    round_added += 1
                        else:
                            state["probing"].discard(item)
                            if (value is True and checked_at + 180 > now
                                    and item not in state["used"] and item not in state["bad"]
                                    and item != state["current"]):
                                # TTL 从本次完整连通性预检完成时计算，绝不借切换重新延长。
                                if state["current"] is None and not state["busy"]:
                                    state["current"], state["current_until"] = item, checked_at + 180
                                elif len(state["good"]) < 5:
                                    state["good"][item] = checked_at + 180
                            elif value is not True:
                                state["bad"][item] = now + 600
                                while len(state["bad"]) > 512:
                                    state["bad"].pop(next(iter(state["bad"])))
                        # 每条预检完成即通知，不能等待同批的慢节点。
                        state["condition"].notify_all()
                if (not sources and not any(kind == "source" for kind, item in pending.values())
                        and round_added == 0):
                    with state["condition"]:
                        if _知乎分享预取有效(state, epoch, stopped):
                            state["next_fetch_at"] = max(state["next_fetch_at"], time.monotonic() + backoff)
                    backoff = min(60.0, backoff * 2)
                elif round_added:
                    backoff = 5.0
                continue
            with state["condition"]:
                if not _知乎分享预取有效(state, epoch, stopped):
                    break
                now = time.monotonic()
                _知乎分享整理预取(state, now)
                cached = int(state["current"] is not None) + len(state["good"])
                if cached < 6 and state["candidates"]:
                    continue
                wake_at = (
                    min([state["current_until"]] if state["current"] is not None and not state["busy"] else [now + 180])
                    if cached >= 6 else max(now + 0.25, state["next_fetch_at"]))
                if state["good"]:
                    wake_at = min(wake_at, min(state["good"].values()))
                state["condition"].wait(max(0.01, wake_at - now))
    finally:
        stopped.set()
        for future in pending:
            future.cancel()
        pool.shutdown(wait=True, cancel_futures=True)
        with state["condition"]:
            if state["worker"] is threading.current_thread():
                state["worker"] = None
            if state["epoch"] is epoch:
                state["active"] = False
                state["probing"].clear()
            state["condition"].notify_all()


def _启动知乎分享预取() -> None:
    state = _知乎分享代理状态
    with state["condition"]:
        worker = state["worker"]
        if worker is not None and worker.is_alive():
            return
        if not _服务运行:
            return
        state["active"] = True
        state["epoch"] = object()
        state["stop_event"] = threading.Event()
        state["probing"].clear()
        _知乎分享整理预取(state, time.monotonic())
        worker = threading.Thread(
            target=_知乎分享预取循环,
            args=(state, state["epoch"], state["stop_event"]),
            name="zhihu-share-prefetch-coordinator", daemon=True)
        state["worker"] = worker
        worker.start()
        state["condition"].notify_all()


async def _停止知乎分享预取() -> None:
    state = _知乎分享代理状态
    with state["condition"]:
        state["active"] = False
        state["epoch"] = object()
        if state["stop_event"] is not None:
            state["stop_event"].set()
        worker = state["worker"]
        state["current"], state["current_until"] = None, 0.0
        state["busy"], state["lease"] = False, None
        state["good"].clear()
        state["probing"].clear()
        state["condition"].notify_all()
    if worker is not None and worker is not threading.current_thread():
        task = asyncio.create_task(asyncio.to_thread(worker.join))
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        task.result()


def _知乎分享选择代理(excluded: set, deadline: float) -> dict | None:
    """仅借用一个预检完成且未过期的当前槽；选择路径绝不联网或重新预检。"""
    state = _知乎分享代理状态
    with state["condition"]:
        epoch = state["epoch"]
        while state["active"] and state["epoch"] is epoch:
            _知乎公开取消检查()
            now = time.monotonic()
            if now >= deadline:
                return None
            _知乎分享整理预取(state, now)
            if not state["busy"] and state["current"] is not None:
                node = state["current"]
                if node in excluded:
                    state["current"], state["current_until"] = None, 0.0
                    state["condition"].notify_all()
                    continue
                lease = {"node": node, "token": object(), "epoch": epoch}
                state["busy"], state["lease"] = True, lease
                state["used"][node] = now
                while len(state["used"]) > 2048:
                    state["used"].pop(next(iter(state["used"])))
                state["condition"].notify_all()
                return lease
            state["condition"].notify_all()
            state["condition"].wait(min(0.25, deadline - now))
    return None


def _知乎分享释放代理(lease: dict) -> None:
    state = _知乎分享代理状态
    with state["condition"]:
        current = state["lease"]
        if (not isinstance(lease, dict) or not isinstance(current, dict)
                or current["token"] is not lease.get("token")
                or current["epoch"] is not lease.get("epoch")
                or current["node"] != lease.get("node")):
            return
        state["current"], state["current_until"] = None, 0.0
        state["busy"], state["lease"] = False, None
        _知乎分享整理预取(state, time.monotonic())
        state["condition"].notify_all()


def _知乎分享租约有效(lease: dict) -> bool:
    state = _知乎分享代理状态
    with state["condition"]:
        current = state["lease"]
        return bool(state["active"] and state["epoch"] is lease.get("epoch")
                    and state["busy"] and isinstance(current, dict)
                    and current["token"] is lease.get("token")
                    and current["node"] == lease.get("node"))


class _知乎公开请求上下文:
    """每次公开操作独立的真实访客客户端；不接收或安装个人账号。"""

    __slots__ = ("_client", "_direct", "_guest", "_fingerprint", "_prepared", "_原始直连")

    def __init__(self):
        self._client = _知乎_client_ZhihuClient(anonymous=True, restore_attempts=1, timeout=15)
        self._direct = self._client._transport
        self._原始直连 = self._direct
        self._guest = None
        self._fingerprint = None
        self._prepared = None
        self._client._transport = self._传输

    def _校验个人隔离(self) -> None:
        if self._client.account_session is not None or self._client._anonymous is not True:
            raise ValueError("personal_account_forbidden")

    def _校验访客请求头(self, headers: Any) -> None:
        self._校验个人隔离()
        guest = self._client._session
        fingerprint = self._client._fingerprint
        if (not isinstance(guest, _知乎_client_AnonymousSession) or guest.ok is not True
                or not isinstance(fingerprint, _知乎_client_FingerprintSession)
                or fingerprint.ok is not True):
            raise ValueError("public_guest_session_required")
        if self._guest is None:
            self._guest, self._fingerprint = guest, fingerprint
        if self._guest is not guest or self._fingerprint is not fingerprint:
            raise ValueError("public_guest_session_changed")
        expected = {name.lower(): value for name, value in guest.headers().items()}
        expected.update({name.lower(): value for name, value in fingerprint.headers().items()})
        actual = {}
        for name, value in headers.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise ValueError("invalid_share_headers")
            lower = name.lower()
            if lower == "proxy-authorization":
                raise ValueError("share_credentials_forbidden")
            if lower in actual:
                raise ValueError("duplicate_share_headers")
            actual[lower] = value
        for name in {"authorization", "cookie", "x-udid"} | set(expected):
            if actual.get(name) != expected.get(name):
                raise ValueError("public_guest_headers_mismatch")

    def _校验已准备换票(self, data: Any, headers: Any) -> None:
        prepared = self._prepared
        if (prepared is None or prepared[0] is not data or prepared[1] is not headers
                or tuple(headers.items()) != prepared[2]):
            raise ValueError("public_prepared_request_required")
        self._校验访客请求头(headers)

    def _传输(self, url: str, data: bytes | None, headers: Any, timeout: float):
        _知乎公开取消检查()
        self._校验个人隔离()
        if url != "https://api.zhihu.com/kmap/share_restore":
            # 访客初始化、SDK和所有元数据始终用本客户端原始直连会话。
            return _知乎公开元数据传输(self._direct, url, data, headers, timeout)
        if not isinstance(data, bytes) or self._prepared is not None:
            raise ValueError("invalid_share_request")
        self._校验访客请求头(headers)
        self._prepared = (data, headers, tuple(headers.items()))
        try:
            return _知乎公开换票传输(url, data, headers, timeout, 公开上下文=self)
        finally:
            self._prepared = None


def _新知乎公开上下文() -> _知乎公开请求上下文:
    return _知乎公开请求上下文()


_知乎公开游客会话锁 = threading.Lock()
_知乎公开游客会话缓存: dict[str, Any] = {"client": None, "direct": None, "created": 0.0}
_知乎公开游客会话最长复用秒数 = 600.0


def _取可复用知乎公开上下文() -> _知乎公开请求上下文:
    """复用已建立的游客会话，避免每次搜索重新注册游客。

    知乎按客户端累计游客注册次数做风控：并发搜索时每次重新 bootstrap
    都会新增一次 new_flow_check 与 udid_guest，短时间内多次注册会直接
    返回 40361。App 自身只在首次启动注册一次并长期复用，这里同样复用
    已成功的会话；失败或过期时丢弃并重新建立。
    """
    now = time.monotonic()
    with _知乎公开游客会话锁:
        client = _知乎公开游客会话缓存["client"]
        direct = _知乎公开游客会话缓存["direct"]
        created = _知乎公开游客会话缓存["created"]
        if (client is not None and callable(direct)
                and 0 <= now - created <= _知乎公开游客会话最长复用秒数):
            session = getattr(client, "_session", None)
            # 只要游客会话本身有效即可复用；指纹会话缺失时由客户端按需补建，
            # 不因此丢弃已注册的游客身份。
            if isinstance(session, _知乎_client_AnonymousSession) and session.ok is True:
                context = _知乎公开请求上下文.__new__(_知乎公开请求上下文)
                context._client = client
                # _direct 必须指向原始直连，避免 _传输 → 元数据传输 → transport
                # 递归回到自身。
                context._direct = direct
                context._guest = session
                context._fingerprint = getattr(client, "_fingerprint", None)
                context._prepared = None
                context._原始直连 = direct
                return context
        _知乎公开游客会话缓存["client"] = None
        _知乎公开游客会话缓存["direct"] = None
        _知乎公开游客会话缓存["created"] = 0.0
    return _新知乎公开上下文()


def _登记知乎公开游客会话(context: _知乎公开请求上下文) -> None:
    """记录一次成功建立的游客会话，供后续搜索复用。"""
    if not isinstance(context, _知乎公开请求上下文):
        return
    client = getattr(context, "_client", None)
    session = getattr(client, "_session", None)
    if not isinstance(session, _知乎_client_AnonymousSession) or session.ok is not True:
        return
    # context._direct 可能已被调用方包装成带取消检查的局部函数；
    # 只登记未被包装的原始直连传输，复用后由新调用重新包装。
    direct = getattr(context, "_原始直连", None) or getattr(context, "_direct", None)
    if not callable(direct):
        return
    # client._transport 已被本次上下文包装，里面绑定了本次的取消事件。
    # 复用前必须还原成原始直连，否则后续搜索会读到已置位的旧事件而取消。
    client._transport = direct
    with _知乎公开游客会话锁:
        _知乎公开游客会话缓存["client"] = client
        _知乎公开游客会话缓存["direct"] = direct
        _知乎公开游客会话缓存["created"] = time.monotonic()


def _丢弃知乎公开游客会话(context: Any = None) -> None:
    """会话被拒或取消时清除缓存，下一次重新建立。"""
    with _知乎公开游客会话锁:
        client = _知乎公开游客会话缓存["client"]
        if context is None or client is None or getattr(context, "_client", None) is client:
            _知乎公开游客会话缓存["client"] = None
            _知乎公开游客会话缓存["direct"] = None
            _知乎公开游客会话缓存["created"] = 0.0


def _取知乎公开上下文(value: Any = None) -> _知乎公开请求上下文:
    if value is None:
        return _新知乎公开上下文()
    if not isinstance(value, _知乎公开请求上下文):
        raise ValueError("invalid_public_context")
    value._校验个人隔离()
    return value


def _知乎公开换票传输(url: str, data: bytes | None, headers: Any, timeout: float, *,
                    公开上下文: Any = None) -> tuple[int, bytes]:
    """仅公开分享换票明确403后换出口，其他请求不进入此传输。"""
    if url != "https://api.zhihu.com/kmap/share_restore" or not isinstance(data, bytes):
        raise ValueError("invalid_share_request")
    if not isinstance(公开上下文, _知乎公开请求上下文):
        raise ValueError("public_guest_context_required")
    公开上下文._校验已准备换票(data, headers)
    deadline = time.monotonic() + 45
    result = 公开上下文._direct(url, data, headers, min(timeout, 15))
    if result[0] != 403:
        return result
    excluded = set()
    for _ in range(3):
        公开上下文._校验已准备换票(data, headers)
        lease = _知乎分享选择代理(excluded, deadline)
        if lease is None:
            break
        node = lease["node"]
        try:
            _知乎公开取消检查()
            if time.monotonic() >= deadline or not _知乎分享租约有效(lease):
                break
            excluded.add(node)
            try:
                response = _知乎分享代理请求(node, "/kmap/share_restore", data, headers,
                                       min(5, deadline - time.monotonic()), 公开上下文=公开上下文)
            except Exception:
                _知乎分享代理停用(node)
                # 发送结果未知不换下一个节点重放。
                break
            if response[0] == 403:
                result = response
                _知乎分享代理停用(node)
                continue
            return response
        finally:
            _知乎分享释放代理(lease)
    return result


def 解包知乎公开链接(来源: str) -> str:
    """本地提取唯一受支持来源，官方 target 包装不会改写内层票据。"""
    if type(来源) is not str or not 来源 or len(来源) > 16384:
        return ""
    matches = [item for item in _知乎_parser_parse(来源).matches
               if item.matched and item.resource_type in
               {"paid_content", "paid_landing", "article", "answer"}]
    if len(matches) != 1:
        return ""
    source = matches[0].url
    try:
        parts = _知乎_parser_urlsplit(source)
        if (parts.username is not None or parts.password is not None
                or parts.fragment):
            return ""
        if parts.scheme.lower() in {"zhihu", "zhvip"}:
            return source if matches[0].resource_type == "paid_content" else ""
    except (TypeError, ValueError):
        return ""
    return _知乎_parser__unwrap_target(source) or ""


class _知乎聚合落地页解析器(_知乎_content_HTMLParser):
    """只读取官方 textarea#resolved，不执行或采集页面其他内容。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.count = 0
        self.active = False
        self.invalid = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if self.active:
            self.invalid = True
        if any(name == "id" and value == "resolved" for name, value in attrs):
            self.count += 1
            names = [name for name, _ in attrs]
            if (tag != "textarea" or len(set(names)) != len(names)
                    or names.count("hidden") != 1):
                self.invalid = True
            self.active = tag == "textarea"

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.active:
            self.invalid = True
            self.active = False

    def handle_endtag(self, tag):
        if self.active:
            if tag == "textarea":
                self.active = False
            else:
                self.invalid = True

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_comment(self, data):
        if self.active:
            self.invalid = True

    def handle_pi(self, data):
        if self.active:
            self.invalid = True

    def 目标(self, body: bytes) -> str:
        self.feed(body.decode("utf-8", "strict"))
        self.close()
        if self.count != 1 or self.active or self.invalid or not self.parts:
            raise ValueError("invalid_landing_container")

        def unique_pairs(pairs):
            value = {}
            for name, item in pairs:
                if name in value:
                    raise ValueError("duplicate_landing_field")
                value[name] = item
            return value

        value = _知乎_client_json.loads(
            "".join(self.parts), object_pairs_hook=unique_pairs,
            parse_constant=_知乎_client__reject_nonfinite_json)
        if (not isinstance(value, dict) or value.get("name") != "kocApps~polymeric-content"
                or type(value.get("status")) is not int or value["status"] != 200):
            raise ValueError("invalid_landing_schema")
        for key in ("appContext", "contentData", "data"):
            value = value.get(key)
            if not isinstance(value, dict):
                raise ValueError("invalid_landing_schema")
        target = value.get("url")
        if not isinstance(target, str) or _知乎_parser__unwrap_target(target) != target:
            raise ValueError("invalid_landing_target")
        parts = _知乎_parser_urlsplit(target)
        if (parts.hostname not in {"story.zhihu.com", "soia.zhihu.com", "oia.zhihu.com"}
                or not _知乎_parser_re.fullmatch(
                    "/manuscript/paid_column/[0-9]{8,30}/[0-9]{8,30}/?", parts.path)):
            raise ValueError("invalid_landing_chapter")
        return target


def _读取知乎聚合章节来源(来源: str) -> tuple[str | None, str | None, int | None]:
    """匿名直连已验证的官方落地页，15秒/1MiB完整读取且禁止跳转。"""
    status = None
    deadline = time.monotonic() + 15
    try:
        parts = _知乎_parser_urlsplit(来源)
        if (parts.scheme.lower() != "https" or parts.netloc.lower() != "story.zhihu.com"
                or parts.fragment or not _知乎_parser_re.fullmatch(
                    "/mvip/polymeric/content/[0-9]{8,30}/?", parts.path)):
            return None, "invalid_input", None
        opener = _知乎_client_urllib.request.build_opener(
            _知乎_client_urllib.request.ProxyHandler({}), _知乎_client__NoRedirect())
        request = _知乎_client_urllib.request.Request(来源, headers={
            "Accept": "text/html", "User-Agent": "Mozilla/5.0 (compatible; MantouBot)"})
        with opener.open(request, timeout=15) as response:
            status = response.status
            if type(status) is not int or status != 200:
                return None, "http_error", status if type(status) is int else None
            if response.geturl() != 来源:
                return None, "protocol_error", status
            body = _知乎分享有限读取(response, deadline, 1024 * 1024)
        return _知乎聚合落地页解析器().目标(body), None, status
    except _知乎_client_urllib.error.HTTPError as error:
        status = error.code if type(error.code) is int else None
        error.close()
        return None, "http_error", status
    except _知乎_client__ResponseTooLarge:
        return None, "response_too_large", status
    except (ValueError, TypeError, UnicodeError):
        return None, "invalid_response", status
    except Exception:
        return None, "network_error", status


def 转换知乎公开分享(来源: str) -> _知乎_client_BookIdResult:
    """明文离线解析，官方落地页直连解析；仅公开换票403可使用代理。"""
    if type(来源) is not str or not 来源.strip() or len(来源) > 16384:
        return _知乎_client_BookIdResult(
            url="", reason="invalid_input", detail="请提供一条知乎分享链接"
        )
    source = 解包知乎公开链接(来源) or 来源
    context = _新知乎公开上下文()
    matches = [item for item in _知乎_parser_parse(source).matches
               if item.matched and item.resource_type == "paid_landing"]
    if len(matches) == 1 and matches[0].url == source:
        target, reason, status = _读取知乎聚合章节来源(source)
        if target is None:
            result = _知乎_client_BookIdResult(
                url=source, reason=reason, http_status=status,
                detail="官方落地页未返回有效的章节链接")
        else:
            source = target
            result = context._client.decode(source)
    else:
        result = context._client.decode(source)
    # 非 dataclass 字段，官方 to_dict/asdict 不会序列化访客票据或客户端。
    result._public_context = context
    result._resolved_source = source
    return result


# ===== 链接与小说下载 =====

"""链接及书目资料独立公开读取；VIP 正文走 App，无账号或已核实非 VIP 走第三方。"""

import asyncio
import html
import re
import aiohttp
from typing import Any, Callable
from urllib.parse import urlsplit

from ..功能.平台隔离执行 import 创建平台同步调用


_书号规则 = re.compile(r"[0-9]{1,32}")
_最大目录页数 = 1000
_正文字符上限 = 32 * 1024 * 1024
_知乎公开同步调用 = 创建平台同步调用("ZHIHU_PUBLIC", max_workers=1)
_知乎正文同步调用 = 创建平台同步调用("ZHIHU_CONTENT", max_workers=1)
_知乎公开线程上下文 = globals().get("_知乎公开线程上下文") or threading.local()
_知乎公开元数据锁 = globals().get("_知乎公开元数据锁") or threading.Lock()


def _知乎公开取消检查() -> None:
    event = getattr(_知乎公开线程上下文, "cancelled", None)
    if event is not None and event.is_set():
        raise asyncio.CancelledError()


def _知乎公开元数据传输(transport, url, data, headers, timeout):
    """官方元数据沿用旧 zhihu 通道的间隔和拒绝冷却，每页实际发送计时。"""
    target = urlsplit(url)
    if (data is not None or target.scheme != "https" or target.netloc != "api.zhihu.com"
            or not (re.fullmatch(r"/pluton/products/[0-9]{1,32}/paid_column/detail", target.path)
                    or re.fullmatch(r"/km-indep-home/manuscript/[0-9]{1,32}/[0-9]{1,32}/header", target.path)
                    or re.fullmatch(r"/km-indep-home-comm/catalog/[0-9]{1,32}", target.path)
                    or re.fullmatch(r"/km-indep-home/catalog/[0-9]{1,32}/v2", target.path)
                    or target.path in ("/remix-pre-web/paid_columns/native_neighbors", "/search", "/search_v3"))):
        return transport(url, data, headers, timeout)
    started = time.monotonic()
    deadline = started + timeout
    acquired = False
    try:
        while not acquired:
            _知乎公开取消检查()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            acquired = _知乎公开元数据锁.acquire(timeout=min(0.1, remaining))
        while True:
            _知乎公开取消检查()
            now = time.monotonic()
            for key in ("zhihu", ("zhihu", "api.zhihu.com")):
                cooldown = _知乎下载_盐言查询拒绝冷却.get(key)
                if cooldown and cooldown[0] > now:
                    _知乎公开线程上下文.metadata_refusal = (
                        cooldown[1], "channel_cooldown",
                        min(600, _知乎下载_math.ceil(cooldown[0] - now)))
                    reason = "rate_limited" if cooldown[1] == 429 else "access_denied"
                    raise _知乎_client_StoryContentError(reason, "知乎公开资料仍在冷却", cooldown[1])
            wait = _知乎下载_盐言查询下次时间.get("zhihu", 0) - now
            if now >= deadline or wait >= deadline - now:
                raise TimeoutError()
            if wait <= 0:
                break
            event = getattr(_知乎公开线程上下文, "cancelled", None)
            if event is not None:
                event.wait(min(wait, 0.1))
            else:
                time.sleep(min(wait, 0.1))
        _知乎下载_盐言查询下次时间["zhihu"] = time.monotonic() + _知乎下载_盐言查询最短间隔
        status = None
        try:
            response = transport(url, data, headers, max(0.001, deadline - time.monotonic()))
            if isinstance(response, tuple) and len(response) == 2:
                status = response[0]
        except Exception as error:
            # HTTP 层读到状态后可能因响应超限抛错；拒绝冷却仍以已观察状态为准。
            status = getattr(error, "http_status", None)
            raise
        finally:
            if type(status) is int and status in (403, 429):
                key = "zhihu" if status == 429 else ("zhihu", "api.zhihu.com")
                _知乎下载_盐言查询拒绝冷却[key] = (
                    time.monotonic() + _知乎下载_盐言访问拒绝冷却秒数, status)
                _知乎公开线程上下文.metadata_refusal = (
                    status, "remote", _知乎下载_盐言访问拒绝冷却秒数)
        return response
    finally:
        if acquired:
            _知乎公开元数据锁.release()


_知乎请求阶段 = frozenset({"scope", "vip_check", "link", "details", "catalog", "chapter", "search"})
_知乎请求分类 = frozenset({
    "account_changed", "authorization_expired", "invalid_input", "invalid_response",
    "unsupported_resource", "link_failed", "request_failed", "catalog_incomplete",
    "chapter_missing", "chapter_mismatch", "preview_unavailable", "content_too_large",
    "http_error", "api_error", "network_error", "response_too_large", "protocol_error",
    "access_denied", "risk_control", "rate_limited", "login_required", "illegal_request",
    "interface_forbidden", "anonymous_bootstrap_failed", "fingerprint_bootstrap_failed",
    "content_session_failed", "catalog_session_failed", "access_token_expired",
    "account_session_required", "service_rejected", "self_profile_http_error",
    "self_profile_api_error", "self_profile_network_error", "invalid_self_profile_response",
    "self_profile_timeout", "self_profile_disconnected", "self_profile_response_too_large",
    "identity_mismatch", "vip_required", "vip_status_unknown", "account_disabled", "service_stopped",
    "connect_timeout", "read_timeout", "total_timeout", "connection_error", "tls_error",
})
_知乎底层阶段 = frozenset({
    "new_flow_check", "udid", "udid_guest", "guest_token", "session_fields",
    "fingerprint_config", "fingerprint_register", "fingerprint_update",
    "self_profile_get", "self_get", "self_prepare", "identity_check", "unknown",
})
_知乎错误类型 = frozenset({
    "知乎小说错误", "知乎账号错误", "LoginError", "StoryContentError", "StoryCatalogError",
    "BookIdResolutionError", "SessionBootstrapError", "FingerprintBootstrapError",
    "平台执行错误", "TimeoutError", "ConnectionError", "OSError",
    "ValueError", "TypeError", "RuntimeError", "Exception",
})
_知乎身份原因 = frozenset({
    "account_session_missing", "account_expired", "profile_invalid", "token_identity_invalid",
    "profile_identity_invalid", "string_identity_conflict", "numeric_identity_invalid",
    "numeric_identity_conflict",
})


class 知乎小说错误(RuntimeError):
    """只保留受控阶段、分类与数字；异常字符串不包含远端原文。"""

    def __init__(self, stage: str, category: str, http_status: Any = None, code: Any = None,
                 *, request_stage: Any = None, source_error_type: Any = None,
                 business_status: Any = None, retry_after: Any = None,
                 identity_reason: Any = None, source: Any = None):
        self.stage = stage if stage in _知乎请求阶段 else "scope"
        self.category = category if category in _知乎请求分类 else "request_failed"
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None
        self.code = code if type(code) is int and abs(code) < 10**12 else None
        self.request_stage = request_stage if type(request_stage) is str and request_stage in _知乎底层阶段 else "unknown"
        self.source_error_type = source_error_type if type(source_error_type) is str and source_error_type in _知乎错误类型 else "Exception"
        self.business_status = business_status if type(business_status) is int and abs(business_status) < 10**12 else None
        self.retry_after = retry_after if type(retry_after) is int and 0 <= retry_after <= 600 else None
        self.source = source if type(source) is str and source in {"remote", "error_cache", "channel_cooldown"} else "remote"
        self.identity_reason = identity_reason if type(identity_reason) is str and identity_reason in _知乎身份原因 else ""
        super().__init__("知乎小说请求失败")


def _固定错误(stage: str, error: Exception) -> 知乎小说错误:
    if isinstance(error, 知乎小说错误):
        return error
    reason = getattr(error, "category", None) or getattr(error, "reason", None)
    request_stage = getattr(error, "request_stage", None)
    if type(request_stage) is not str or request_stage not in _知乎底层阶段:
        request_stage = getattr(error, "stage", None)
    source_type = getattr(error, "source_error_type", None)
    if type(source_type) is not str or source_type not in _知乎错误类型:
        source_type = type(error).__name__
    return 知乎小说错误(stage, reason if type(reason) is str and reason in _知乎请求分类 else "request_failed",
                         getattr(error, "http_status", None),
                         getattr(error, "error_code", None),
                         request_stage=request_stage, source_error_type=source_type,
                          business_status=getattr(error, "business_status", None),
                          retry_after=getattr(error, "retry_after", None),
                          source=getattr(error, "source", None),
                          identity_reason=getattr(error, "identity_reason", None) or getattr(error, "protocol_reason", None))


def 获取知乎请求错误诊断(error: BaseException, fallback_stage: str = "unknown") -> dict[str, Any]:
    """只投影固定诊断字段，不遍历异常链或读取远端文字。"""
    stages = _知乎请求阶段 | {"app_request", "app_delivery", "create_session", "column_catalog",
                              "share_fetch", "article_fetch", "chapter_header",
                              "body_extract", "body_validate", "delivery", "unknown"}
    stage = getattr(error, "stage", None)
    category = getattr(error, "category", None)
    if type(category) is not str or category not in _知乎请求分类:
        category = getattr(error, "reason", None)
    status = getattr(error, "http_status", None)
    code = getattr(error, "code", None) if isinstance(error, 知乎小说错误) else getattr(error, "error_code", None)
    error_type = type(error).__name__
    request_stage = getattr(error, "request_stage", None)
    if type(request_stage) is not str or request_stage not in _知乎底层阶段:
        request_stage = stage if type(stage) is str and stage in _知乎底层阶段 else "unknown"
    source_type = getattr(error, "source_error_type", None)
    business_status = getattr(error, "business_status", None)
    retry_after = getattr(error, "retry_after", None)
    source = getattr(error, "source", None)
    identity_reason = getattr(error, "identity_reason", None)
    return {
        "stage": stage if type(stage) is str and stage in stages else fallback_stage if type(fallback_stage) is str and fallback_stage in stages else "unknown",
        "category": category if type(category) is str and category in _知乎请求分类 else "unknown",
        "http_status": status if type(status) is int and 100 <= status <= 599 else None,
        "code": code if type(code) is int and abs(code) < 10**12 else None,
        "error_type": error_type if error_type in _知乎错误类型 else "Exception",
        "request_stage": request_stage,
        "source_error_type": source_type if type(source_type) is str and source_type in _知乎错误类型 else error_type if error_type in _知乎错误类型 else "Exception",
        "business_status": business_status if type(business_status) is int and abs(business_status) < 10**12 else None,
        "retry_after": retry_after if type(retry_after) is int and 0 <= retry_after <= 600 else None,
        "source": source if type(source) is str and source in {"remote", "error_cache", "channel_cooldown"} else "remote",
        "identity_reason": identity_reason if type(identity_reason) is str and identity_reason in _知乎身份原因 else "",
    }


def _清理文本(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"</?em\s*>", "", html.unescape(value), flags=re.I).strip()


def _作者(value: Any) -> str:
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return "未知"
    names = []
    for item in value:
        if not isinstance(item, dict):
            continue
        # Reader 为 ManuscriptAuthorInfo.name；合集 KmAuthor 则包装为 user.name。
        user = item.get("user")
        name = _清理文本(item.get("name"))
        if not name and isinstance(user, dict):
            name = _清理文本(user.get("name"))
        if name:
            names.append(name)
    return "、".join(dict.fromkeys(name for name in names if name)) or "未知"


def _状态(value: Any) -> str:
    return "完结" if value is True else "连载" if value is False else "未知"


def _字数(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


def _章节字数(value: Any) -> str | None:
    """保留官方章节显示字数，不用正文长度或合集字数补齐。"""
    if not isinstance(value, str) or len(value) > 64:
        return None
    text = re.sub(r"\s+", "", value)
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(万|亿)?字?", text)
    if match is None or not any(char in "123456789" for char in match[1]):
        return None
    if match[2] is None and "." in match[1] and any(char != "0" for char in match[1].split(".", 1)[1]):
        return None
    return value.strip()


def 解析知乎章节公开资料(payload: Any, book_id: str, section_id: str) -> dict[str, Any]:
    """只接受同一本、同一章的公开资料，合集字段不能替代章节字段。"""
    if not isinstance(payload, dict):
        raise 知乎小说错误("details", "invalid_response")
    base, parent = payload.get("base"), payload.get("parent")
    if (not isinstance(base, dict) or not isinstance(parent, dict)
            or any(type(value) not in (str, int) or str(value) != expected
                   for value, expected in (
                       (base.get("business_id"), book_id),
                       (base.get("id"), section_id), (parent.get("id"), book_id)))):
        raise 知乎小说错误("details", "invalid_response")
    title = _清理文本(payload.get("title") or base.get("title"))
    if not title or len(title) > 500:
        raise 知乎小说错误("details", "invalid_response")
    return {
        "book_id": book_id, "section_id": section_id, "title": title,
        "author": _作者(payload.get("authors")),
        "status": _状态(payload.get("is_finished")),
        "word_count": _章节字数(payload.get("word_count_text")) or _字数(payload.get("word_count")),
        "is_long": payload.get("is_long") if type(payload.get("is_long")) is bool else None,
    }


async def 获取知乎章节公开资料(
    book_id: str, section_id: str, *, 公开上下文: Any = None,
) -> dict[str, Any]:
    """同一游客上下文只保留章节元数据，不解析或交付附带预览内容。"""
    book_id = _公开书号(book_id, "details")
    section_id = _公开书号(section_id, "details")
    context = _取知乎公开上下文(公开上下文)
    payload = await _公开调用(
        "details", lambda: context._client.get_chapter_detail(book_id, section_id))
    metadata = 解析知乎章节公开资料(payload, book_id, section_id)
    if metadata["is_long"] is not True and (
            metadata["status"] == "未知" or metadata["word_count"] is None):
        display = await _公开调用(
            "details", lambda: context._client.get_chapter_metadata(book_id, section_id))
        if (not isinstance(display, dict) or display.get("id") != section_id
                or not isinstance(display.get("parent"), dict)
                or display["parent"].get("id") != book_id
                or _清理文本(display.get("title")) != metadata["title"]):
            raise 知乎小说错误("details", "invalid_response")
        if metadata["status"] == "未知":
            metadata["status"] = _状态(display.get("is_finished"))
        if metadata["word_count"] is None:
            metadata["word_count"] = _章节字数(display.get("word_count_text"))
    return metadata


async def 获取知乎长篇目录范围(
    book_id: str, section_id: str, *, 章节资料: dict[str, Any],
    公开上下文: Any = None,
) -> dict[str, Any]:
    """双重长篇标记和完整目录均确认后，才扩大当前章节的下载范围。"""
    if (章节资料.get("book_id") != book_id or 章节资料.get("section_id") != section_id
            or 章节资料.get("is_long") is not True):
        raise 知乎小说错误("catalog", "invalid_input")
    catalog = await 获取知乎小说目录(book_id, 公开上下文=公开上下文)
    rows = getattr(catalog, "chapters", ())
    if (getattr(catalog, "bookid", None) != book_id
            or getattr(catalog, "complete", None) is not True
            or getattr(catalog, "is_long", None) is not True
            or not _清理文本(getattr(catalog, "title", None))
            or not rows or not any(row.section_id == section_id for row in rows)
            or any(getattr(row, "has_work_group", True) for row in rows)):
        raise 知乎小说错误("catalog", "catalog_incomplete")
    return {
        "title": _清理文本(catalog.title), "author": 章节资料["author"],
        "intro": "", "status": "未知", "word_count": None,
        "column_id": book_id, "download_scope": "long",
        "chapters": [
            {"id": row.section_id, "title": row.title,
             "serial_number_text": row.serial_number_text,
             "word_count": _章节字数(row.word_count_text) or _字数(row.word_count)}
            for row in rows
        ],
    }


def _付费链接(source: Any) -> list[Any]:
    if not isinstance(source, str):
        return []
    return [item for item in parse(source).matches
            if item.matched and item.resource_type in {"paid_content", "paid_landing"}]


def 提取知乎小说来源(文本: Any) -> str:
    """离线规范唯一小说链接；分享票据的原查询串不重新编码。"""
    matches = _付费链接(文本)
    if len(matches) != 1:
        return ""
    match = matches[0]
    try:
        parsed = urlsplit(match.url)
        scheme = parsed.scheme.lower()
        if parsed.username is not None or parsed.password is not None:
            return ""
        if scheme not in {"https", "zhihu", "zhvip"}:
            return ""
        if scheme == "https" and parsed.port not in (None, 443):
            return ""
    except (TypeError, ValueError):
        return ""
    book_id = match.ids.get("book_id")
    section_id = match.ids.get("section_id")
    if book_id is not None:
        if not re.fullmatch(r"[0-9]{8,30}", book_id):
            return ""
        if section_id is not None:
            if not re.fullmatch(r"[0-9]{8,30}", section_id):
                return ""
            return f"https://story.zhihu.com/manuscript/paid_column/{book_id}/{section_id}"
        return f"https://www.zhihu.com/xen/market/remix/paid_column/{book_id}"
    # 落地页须在线读取真实章节目标；入口内容编号不能作为书号。
    return match.url if match.link_form in {"paid_share", "paid_landing"} else ""


async def _校验快照(snapshot: dict[str, Any], config: Any) -> None:
    try:
        valid = (isinstance(snapshot, dict) and snapshot.get("is_vip") is True
                 and await 校验知乎VIP登录态(snapshot, config))
    except asyncio.CancelledError:
        raise
    except Exception as error:
        raise _固定错误("vip_check", error) from None
    if valid is not True:
        identity_guard = snapshot.get("is_identity_current") if isinstance(snapshot, dict) else None
        if callable(identity_guard) and identity_guard() is True:
            raise 知乎小说错误("vip_check", "authorization_expired", request_stage="identity_check")
        raise 知乎小说错误("scope", "account_changed")


def _校验知乎计算身份(snapshot: dict[str, Any]) -> None:
    """本地计算只检查固定身份；会员新鲜度仍在真实正文请求边界核验。"""
    guard = snapshot.get("is_identity_current") if isinstance(snapshot, dict) else None
    client = snapshot.get("client") if isinstance(snapshot, dict) else None
    account = getattr(client, "account_session", None)
    if account is not None and account.is_expired() is True:
        raise 知乎小说错误("vip_check", "access_token_expired", request_stage="identity_check")
    if (not callable(guard) or guard() is not True
            or getattr(client, "_anonymous", None) is not False
            or account is None):
        raise 知乎小说错误("scope", "account_changed")


async def _请求(snapshot: dict[str, Any], config: Any, stage: str,
              action: Callable[[Any], Any], *, _交付前校验: bool = False) -> Any:
    """仅执行固定个人客户端的正文准备/解密，不在此线程发 HTTP 或读库。"""
    _校验知乎计算身份(snapshot)
    client = snapshot.get("client")
    gate = threading.Lock()
    state = {"started": False, "cancelled": False}

    def execute() -> Any:
        with gate:
            if state["cancelled"]:
                return None
            state["started"] = True
        _校验知乎计算身份(snapshot)
        value = action(client)
        _校验知乎计算身份(snapshot)
        return value

    async def collect() -> tuple[bool, Any]:
        try:
            return True, await _知乎正文同步调用(execute)
        except Exception as error:
            return False, error

    task = asyncio.create_task(collect())
    try:
        ok, result = await asyncio.shield(task)
    except asyncio.CancelledError:
        with gate:
            state["cancelled"] = True
            started = state["started"]
        if not started:
            task.cancel()
        # 已开始的本地计算收尾后丢弃结果；排队项不得在取消后触碰旧客户端。
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.result()
        raise
    if not ok:
        raise _固定错误(stage, result) from None
    _校验知乎计算身份(snapshot)
    if _交付前校验:
        await _校验快照(snapshot, config)
    return result


async def _公开调用(stage: str, action: Callable[[], Any], *,
              _取消事件: Any = None) -> Any:
    """独立公开只读操作；取消排队工作，已发送操作收尾且不重放。"""
    gate = threading.Lock()
    state = {"started": False, "cancelled": False}
    cancelled = _取消事件 if _取消事件 is not None else threading.Event()

    def execute() -> Any:
        with gate:
            if state["cancelled"]:
                return None
            state["started"] = True
        previous = getattr(_知乎公开线程上下文, "cancelled", None)
        previous_refusal = getattr(_知乎公开线程上下文, "metadata_refusal", None)
        _知乎公开线程上下文.cancelled = cancelled
        _知乎公开线程上下文.metadata_refusal = None
        try:
            _知乎公开取消检查()
            value = action()
            _知乎公开取消检查()
            return value
        finally:
            state["metadata_refusal"] = _知乎公开线程上下文.metadata_refusal
            _知乎公开线程上下文.cancelled = previous
            _知乎公开线程上下文.metadata_refusal = previous_refusal

    async def collect() -> tuple[bool, Any]:
        try:
            return True, await _知乎公开同步调用(execute)
        except Exception as error:
            return False, error

    task = asyncio.create_task(collect())
    try:
        ok, result = await asyncio.shield(task)
    except asyncio.CancelledError:
        cancelled.set()
        with gate:
            state["cancelled"] = True
            started = state["started"]
        if not started:
            task.cancel()
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.result()
        raise
    refusal = state.get("metadata_refusal")
    if refusal is not None:
        status, source, retry_after = refusal
        # 目录会将失败转换成部分结果；本次确实观察到的拒绝仍须保留。
        error = _固定错误(stage, result) if not ok else 知乎小说错误(stage, "http_error", status)
        error.http_status = status
        error.source = source
        error.retry_after = retry_after
        raise error from None
    if not ok:
        raise _固定错误(stage, result) from None
    return result


async def 转换知乎小说链接(来源: str) -> BookIdResult:
    """只转换本次分享；结果可供 App 正文和原盐言流程共同复用。"""
    if not isinstance(来源, str) or not 来源.strip() or len(来源) > 16384:
        raise 知乎小说错误("link", "invalid_input")
    return await _公开调用("link", lambda: 转换知乎公开分享(来源))


def _公开书号(书籍编号: Any, stage: str) -> str:
    if not isinstance(书籍编号, str) or not _书号规则.fullmatch(书籍编号):
        raise 知乎小说错误(stage, "invalid_input")
    return 书籍编号


_知乎找书展示并发数 = 4
_知乎找书展示超时秒数 = 2.5
_知乎找书展示响应上限 = 1024 * 1024


def 创建知乎找书展示HTTP会话(并发数: Any = _知乎找书展示并发数) -> Any:
    """找书列表只读展示通道：不签名、不带账号 Cookie，也不占正文通道间隔。"""
    上限 = 并发数 if type(并发数) is int and 1 <= 并发数 <= _知乎找书展示并发数 else _知乎找书展示并发数
    return aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=_知乎找书展示超时秒数),
        connector=aiohttp.TCPConnector(limit=上限, limit_per_host=上限, ttl_dns_cache=300),
        cookie_jar=aiohttp.DummyCookieJar(), trust_env=False,
    )


def _知乎合集状态(value: Any) -> str:
    """合集详情 serial_status 仅接受已核实的 end/serial，其他值保持未知。"""
    if type(value) is not str:
        return "未知"
    return {"end": "完结", "serial": "连载"}.get(value.strip().casefold(), "未知")


async def _知乎展示只读对象(客户端: Any, url: str) -> dict[str, Any]:
    """找书展示用免签名只读 GET；完整读取有界 JSON 对象，不跟随重定向。"""
    if 客户端 is None or not callable(getattr(客户端, "get", None)):
        raise 知乎小说错误("details", "invalid_input")
    try:
        async with asyncio.timeout(_知乎找书展示超时秒数):
            async with 客户端.get(
                url, allow_redirects=False,
                headers={"Accept": "application/json", "User-Agent": "mantoubot/yanyan"},
            ) as response:
                status = response.status
                if type(status) is not int or status != 200:
                    raise 知乎小说错误(
                        "details", "http_error", status if type(status) is int and 100 <= status <= 599 else None)
                raw = bytearray()
                async for 分块 in response.content.iter_chunked(65536):
                    raw.extend(分块)
                    if len(raw) > _知乎找书展示响应上限:
                        raise 知乎小说错误("details", "response_too_large", status)
    except asyncio.CancelledError:
        raise
    except 知乎小说错误:
        raise
    except TimeoutError:
        raise 知乎小说错误("details", "total_timeout") from None
    except (aiohttp.ClientError, OSError) as error:
        category = "tls_error" if isinstance(error, (aiohttp.ClientSSLError, _知乎分享_ssl.SSLError)) else "network_error"
        raise 知乎小说错误("details", category) from None
    except Exception as error:
        raise _固定错误("details", error) from None
    try:
        payload = _知乎_client_json.loads(bytes(raw).decode("utf-8", "strict"))
    except (ValueError, UnicodeError, RecursionError):
        raise 知乎小说错误("details", "invalid_response", 200) from None
    if not isinstance(payload, dict):
        raise 知乎小说错误("details", "invalid_response", 200)
    return payload


async def 获取知乎找书展示资料(
    客户端: Any, 书籍编号: Any, 章节编号: Any,
) -> dict[str, Any]:
    """只读章节作者与合集明确状态；不读取目录、正文或个人账号。"""
    book_id = _公开书号(书籍编号, "details")
    section_id = _公开书号(章节编号, "details")
    if not _服务运行:
        raise 知乎小说错误("details", "service_stopped")
    if 客户端 is None or not callable(getattr(客户端, "get", None)):
        raise 知乎小说错误("details", "invalid_input")
    详情, 章节 = await asyncio.gather(
        _知乎展示只读对象(
            客户端, "https://api.zhihu.com/pluton/products/" + book_id + "/paid_column/detail"),
        _知乎展示只读对象(
            客户端, f"https://api.zhihu.com/km-indep-home/manuscript/{book_id}/{section_id}/header"),
        return_exceptions=True,
    )
    for 结果 in (详情, 章节):
        if isinstance(结果, asyncio.CancelledError):
            raise 结果
    if isinstance(详情, BaseException) and isinstance(章节, BaseException):
        raise 详情
    状态 = "未知"
    if not isinstance(详情, BaseException):
        编号 = 详情.get("id")
        if type(编号) not in (str, int) or str(编号) != book_id:
            raise 知乎小说错误("details", "invalid_response", 200)
        状态 = _知乎合集状态(详情.get("serial_status"))
    # 章节头的 authors 才是本篇作者；合集 authors 可能包含整本合集的全部作者。
    作者, 标题 = "未知", ""
    if not isinstance(章节, BaseException):
        base, parent = 章节.get("base"), 章节.get("parent")
        if (not isinstance(base, dict) or not isinstance(parent, dict)
                or any(type(value) not in (str, int) or str(value) != expected
                       for value, expected in (
                           (base.get("business_id"), book_id),
                           (base.get("id"), section_id), (parent.get("id"), book_id)))):
            raise 知乎小说错误("details", "invalid_response", 200)
        标题 = _清理文本(章节.get("title") or base.get("title"))
        作者 = _作者(章节.get("authors"))
    return {
        "book_id": book_id, "section_id": section_id,
        "author": 作者, "title": 标题, "status": 状态,
    }


async def 获取知乎小说详情(书籍编号: str, *, 公开上下文: Any = None) -> dict[str, Any]:
    book_id = _公开书号(书籍编号, "details")
    context = _取知乎公开上下文(公开上下文)
    return await _公开调用(
        "details", lambda: context._client.get_book_detail(book_id))


async def 获取知乎小说目录(书籍编号: str, *, 公开上下文: Any = None) -> Any:
    book_id = _公开书号(书籍编号, "catalog")
    context = _取知乎公开上下文(公开上下文)
    return await _公开调用(
        "catalog", lambda: context._client.get_catalog(
            book_id, max_pages=_最大目录页数))


def _书目详情(payload: Any, book_id: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise 知乎小说错误("details", "invalid_response")
    value = payload.get("id")
    if type(value) not in (str, int) or str(value) != book_id:
        raise 知乎小说错误("details", "invalid_response")
    title = _清理文本(payload.get("title"))
    if not title:
        raise 知乎小说错误("details", "invalid_response")
    return {
        "title": title, "author": _作者(payload.get("authors")), "intro": "",
        "status": _状态(payload.get("update_finished")), "column_id": book_id,
        "word_count": _字数(payload.get("word_count")), "chapters": [],
        "content_completeness": "unknown",
    }


def _正文(story: Any, book_id: str, chapter_id: str, expected_title: str = "",
        serial_number_text: str = "") -> dict[str, Any]:
    if str(getattr(story, "bookid", "")) != book_id or str(getattr(story, "section_id", "")) != chapter_id:
        raise 知乎小说错误("chapter", "chapter_mismatch")
    title = _清理文本(getattr(story, "title", None))
    content = getattr(story, "text", None)
    if not title or not isinstance(content, str) or not content.strip():
        raise 知乎小说错误("chapter", "chapter_missing")
    # is_free=False 只是收费属性；只有明确截断配置阻止把此响应拼为全文。
    evidence = getattr(story, "preview_evidence", ())
    if not isinstance(evidence, (tuple, list)) or any(not isinstance(item, str) for item in evidence):
        raise 知乎小说错误("chapter", "invalid_response")
    if "truncate_jump_url_present" in evidence:
        raise 知乎小说错误("chapter", "preview_unavailable")
    if expected_title and title != expected_title:
        # Reader 会把官方目录的序号拼入标题；只接受目录已明确给出的同一序号。
        with_serial = serial_number_text + expected_title
        if not serial_number_text or re.sub(r"\s+", "", title) != re.sub(r"\s+", "", with_serial):
            raise 知乎小说错误("chapter", "chapter_mismatch")
    authors = getattr(story, "authors", ())
    author = _作者([{"name": name} for name in authors]) if isinstance(authors, (list, tuple)) else "未知"
    return {
        "id": chapter_id, "title": title, "content": content,
        "author": author, "status": _状态(getattr(story, "is_finished", None)),
        "word_count": _章节字数(getattr(story, "word_count_text", None)),
    }


_知乎正文并发数 = 100


def _创建知乎正文会话():
    session = aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(limit=_知乎正文并发数, limit_per_host=_知乎正文并发数, ttl_dns_cache=300),
        timeout=aiohttp.ClientTimeout(total=30, sock_connect=8, sock_read=25),
        cookie_jar=aiohttp.DummyCookieJar(), trust_env=False,
        auto_decompress=False,
    )
    if hasattr(session, '_retry_connection'):
        session._retry_connection = False
    return session


async def _按知乎目录并发(rows, action):
    """Fixed workers bound both queued requests and retained task objects."""
    rows = tuple(rows)
    results = [None] * len(rows)
    next_index = 0
    failed = False

    async def worker():
        nonlocal next_index, failed
        while not failed and next_index < len(rows):
            index = next_index
            next_index += 1
            try:
                results[index] = await action(rows[index])
            except BaseException:
                failed = True
                raise

    tasks = [asyncio.create_task(worker()) for _ in range(min(_知乎正文并发数, len(rows)))]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        failed = True
        for task in tasks:
            task.cancel()
        cleanup = asyncio.gather(*tasks, return_exceptions=True)
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                continue
        cleanup.result()
        raise
    return results


async def _读取知乎异步正文(snapshot, config, session, book_id, section_id):
    url = f"https://story.zhihu.com/manuscript/paid_column/{book_id}/{section_id}"
    prepared = await _请求(snapshot, config, "chapter", lambda client: client.prepare_content_request(url))
    target, body, fields, timeout, prepared_book, prepared_section, trans_key = prepared
    parsed = urlsplit(target)
    if (parsed.scheme != 'https' or parsed.hostname != 'api.zhihu.com'
            or parsed.port not in (None, 443)
            or prepared_book != book_id or prepared_section != section_id
            or parsed.path != f'/remix-pre-web/manuscript/{book_id}/{section_id}/content'):
        raise 知乎小说错误('chapter', 'invalid_response')
    try:
        await _校验快照(snapshot, config)
    except 知乎小说错误 as error:
        if error.stage != "vip_check" or error.category != "authorization_expired":
            raise
        # 仅正文尚未发送时，处理续验完成到唤醒之间的会员时限边界。
        await _校验快照(snapshot, config)
    guard = snapshot.get('is_current')
    if not callable(guard) or guard() is not True:
        await _校验快照(snapshot, config)
        if not callable(guard) or guard() is not True:
            raise 知乎小说错误('scope', 'authorization_expired')
    try:
        from yarl import URL
        async with asyncio.timeout(timeout):
            async with session.post(
                URL(target, encoded=True), data=body, headers=fields,
                allow_redirects=False, skip_auto_headers={'Accept', 'Accept-Encoding', 'User-Agent', 'Content-Type'},
            ) as response:
                status = response.status
                if type(status) is not int or status != 200:
                    category = 'access_denied' if status in (401, 403, 451) else 'http_error'
                    raise 知乎小说错误('chapter', category, status)
                if response.content_length is not None and response.content_length > _知乎_client_MAX_RESPONSE_BYTES:
                    raise 知乎小说错误('chapter', 'response_too_large', status)
                raw = bytearray()
                async for part in response.content.iter_chunked(65536):
                    raw.extend(part)
                    if len(raw) > _知乎_client_MAX_RESPONSE_BYTES:
                        raise 知乎小说错误('chapter', 'response_too_large', status)
                response_fields = tuple((name.decode('latin-1'), value.decode('latin-1')) for name, value in response.raw_headers)
    except asyncio.CancelledError:
        raise
    except (aiohttp.ClientError, TimeoutError, OSError) as error:
        category = "network_error"
        if isinstance(error, (_知乎分享_ssl.SSLError, aiohttp.ClientSSLError)):
            category = "tls_error"
        elif type(error).__name__ in {"ConnectionTimeoutError", "ClientConnectorDNSError"}:
            category = "connect_timeout" if isinstance(error, TimeoutError) else "connection_error"
        elif type(error).__name__ in {"SocketTimeoutError", "ServerTimeoutError"}:
            category = "read_timeout"
        elif isinstance(error, TimeoutError):
            category = "total_timeout"
        elif isinstance(error, (ConnectionError, aiohttp.ClientConnectionError)):
            category = "connection_error"
        raise 知乎小说错误('chapter', category) from None
    except Exception as error:
        raise _固定错误('chapter', error) from None
    await _校验快照(snapshot, config)
    def decode(_client):
        # CookieJar 使用客户端原锁；在计算线程等待它，不阻塞事件循环。
        http = getattr(_client, '_http_session', None)
        if http is not None:
            http.accept_async_response(target, fields, status, response_fields)
        response = _知乎_content_parse_content_response(status, bytes(raw), _知乎_client_MAX_RESPONSE_BYTES)
        return _知乎_content_decode_content_response(response, book_id, section_id, trans_key)
    return await _请求(snapshot, config, 'chapter', decode, _交付前校验=True)


def _校验知乎书籍转换(result: Any) -> tuple[str, str | None]:
    if getattr(result, "resource_type", None) in {"answer", "article"}:
        raise 知乎小说错误("link", "unsupported_resource")
    if getattr(result, "ok", None) is not True:
        reason = getattr(result, "reason", None)
        raise 知乎小说错误(
            "link", reason if type(reason) is str and reason in _知乎请求分类 else "link_failed",
            getattr(result, "http_status", None), getattr(result, "error_code", None))
    if getattr(result, "resource_type", None) != "paid_content":
        raise 知乎小说错误("link", "unsupported_resource")
    book_id = _公开书号(getattr(result, "book_id", None), "link")
    chapter_id = getattr(result, "section_id", None)
    if chapter_id is not None:
        chapter_id = _公开书号(chapter_id, "link")
    return book_id, chapter_id


async def 获取知乎公开书籍(已解析结果: Any) -> dict[str, Any]:
    """先用转换所得真实书号读取 App 详情，再确定本次章节范围。"""
    book_id, chapter_id = _校验知乎书籍转换(已解析结果)
    context = _取知乎公开上下文(getattr(已解析结果, "_public_context", None))
    details = await 获取知乎小说详情(book_id, 公开上下文=context)
    book = _书目详情(details, book_id)
    if chapter_id:
        metadata = await 获取知乎章节公开资料(book_id, chapter_id, 公开上下文=context)
        if metadata["is_long"] is True:
            scope = await 获取知乎长篇目录范围(
                book_id, chapter_id, 章节资料=metadata, 公开上下文=context)
            return {**book, **scope, "status": book["status"], "word_count": book["word_count"]}
        # 合集资料不能冒充本章作者、状态或字数；缺失时仍保留未知。
        return {
            **metadata, "intro": "", "column_id": book_id, "download_scope": "chapter",
            "chapters": [{"id": chapter_id, "title": metadata["title"]}],
        }
    catalog = await 获取知乎小说目录(book_id, 公开上下文=context)
    rows = getattr(catalog, "chapters", ())
    if (getattr(catalog, "bookid", None) != book_id
            or getattr(catalog, "complete", None) is not True or not rows):
        raise 知乎小说错误("catalog", "catalog_incomplete")
    chapters, seen = [], set()
    for row in rows:
        cid, title = getattr(row, "section_id", None), _清理文本(getattr(row, "title", None))
        if (getattr(row, "bookid", None) != book_id or not isinstance(cid, str)
                or not _书号规则.fullmatch(cid) or cid in seen or not title):
            raise 知乎小说错误("catalog", "invalid_response")
        seen.add(cid)
        chapters.append({"id": cid, "title": title,
                         "serial_number_text": getattr(row, "serial_number_text", "")})
    return {**book, "chapters": chapters, "download_scope": "column"}


async def _校验知乎无账号(binding: dict, config: Any) -> None:
    """第三方发前和交付前均确认仍是本次成功读库得到的无账号状态。"""
    bound, identity = binding.get("bound"), binding.get("identity")
    if (not isinstance(bound, dict) or not isinstance(identity, dict)
            or not _会员身份仍有效(config, bound, identity)):
        raise 知乎小说错误("scope", "account_changed")
    raw = await _调用(_读原值, bound)
    if (not _会员身份仍有效(config, bound, identity) or raw != identity["raw"]
            or _解析状态(raw).get("account") is not None):
        raise 知乎小说错误("scope", "account_changed")


async def _校验知乎非VIP(snapshot: dict, config: Any) -> None:
    """第三方正文只接受同一有效账号明确的非会员状态，最多复用60秒。"""
    if not isinstance(snapshot, dict) or snapshot.get("is_vip") is not False:
        raise 知乎小说错误("vip_check", "vip_required")
    current = await 获取知乎VIP登录态(
        config, _严格=True, _允许非VIP=True, _预期快照=snapshot)
    if (not isinstance(current, dict) or current.get("is_vip") is not False
            or not callable(current.get("is_current")) or current["is_current"]() is not True):
        raise 知乎小说错误("vip_check", "authorization_expired")


async def _读取知乎VIP书籍(书籍: dict[str, Any], snapshot: dict, 配置: Any) -> dict[str, Any]:
    """正文使用已固定账号；书号、章节及详情均来自先前官方 App 查询。"""
    _校验知乎计算身份(snapshot)
    book_id = 书籍["column_id"]
    total = 0
    async with _创建知乎正文会话() as body_session:
        async def read_chapter(row):
            nonlocal total
            cid = row["id"]
            # 单章 Reader 已严格核对双 ID；其标题可能自带序号，不猜测或删除前缀。
            expected_title = "" if 书籍.get("download_scope") == "chapter" else row["title"]
            story = await _读取知乎异步正文(snapshot, 配置, body_session, book_id, cid)
            chapter = _正文(story, book_id, cid, expected_title, row.get("serial_number_text", ""))
            total += len(chapter["content"])
            if total > _正文字符上限:
                raise 知乎小说错误("chapter", "content_too_large")
            return chapter
        chapters = await _按知乎目录并发(书籍["chapters"], read_chapter)
    await _校验快照(snapshot, 配置)
    if len(chapters) != len(书籍["chapters"]):
        raise 知乎小说错误("chapter", "chapter_missing")
    book = dict(书籍)
    if book.get("download_scope") == "chapter":
        # Reader 也是同一官方章节；有已核实的新字段时才补充公开章节头。
        for key in ("title", "author", "status", "word_count"):
            value = chapters[0][key]
            if value not in (None, "", "未知"):
                book[key] = value
    book["chapters"] = chapters
    return book


# ===== 知乎小说：独立游客搜索 =====
_知乎搜索修订 = object()


class _知乎搜索结果(list):
    """保留成功分页；调用方可据 incomplete 禁止写入完整结果缓存。"""

    def __init__(self):
        super().__init__()
        self.raw_card_count = 0
        self.incomplete = False
        self.failure_category = ""
        self.http_status = None
        self.code = None
        self.source = "remote"
        self.retry_after = None


def _知乎搜索数字(value):
    if type(value) is int and abs(value) < 10**12:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,11}", value):
        return int(value)
    return None


def _知乎搜索固定错误(error):
    if isinstance(error, 知乎小说错误):
        return error
    status = getattr(error, "http_status", None)
    if isinstance(error, (_知乎_http_session__ResponseTooLarge, _知乎_client__ResponseTooLarge)):
        return 知乎小说错误("search", "response_too_large", status)
    if isinstance(error, TimeoutError):
        return 知乎小说错误("search", "total_timeout", status)
    if isinstance(error, (ConnectionError, OSError)):
        return 知乎小说错误("search", "network_error", status)
    return _固定错误("search", error)


def _知乎搜索响应(status, raw):
    if type(status) is not int or not 100 <= status <= 599:
        raise 知乎小说错误("search", "invalid_response")
    if not isinstance(raw, (str, bytes)):
        raise 知乎小说错误("search", "invalid_response", status)
    if isinstance(raw, bytes):
        if len(raw) > 2 * 1024 * 1024:
            raise 知乎小说错误("search", "response_too_large", status)
        try:
            raw = raw.decode("utf-8")
        except UnicodeError:
            raise 知乎小说错误("search", "invalid_response", status) from None
    elif len(raw.encode("utf-8")) > 2 * 1024 * 1024:
        raise 知乎小说错误("search", "response_too_large", status)
    try:
        payload = _知乎_client_json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        category = "rate_limited" if status == 429 else "access_denied" if status == 403 else "http_error" if status != 200 else "invalid_response"
        raise 知乎小说错误("search", category, status) from None
    if not isinstance(payload, dict):
        raise 知乎小说错误("search", "invalid_response", status)
    error = payload.get("error")
    error_fields = error if isinstance(error, dict) else {}
    values = [value for value in (payload.get("code"), payload.get("status_code"),
              payload.get("statusCode"), error_fields.get("code")) if value is not None]
    if any(_知乎搜索数字(value) is None for value in values):
        raise 知乎小说错误("search", "invalid_response", status)
    code = next((_知乎搜索数字(value) for value in values
                 if _知乎搜索数字(value) not in (0, 200)), None)
    if status != 200 or error is not None or code is not None or payload.get("need_login") is True:
        category = ("rate_limited" if status == 429 or code == 429 else
                    "login_required" if status == 401 or code in (401, 40353, 50004)
                    or payload.get("need_login") is True else
                    "risk_control" if code == 40362 else
                    "access_denied" if status in (403, 451) else
                    "api_error" if status == 200 else "http_error")
        raise 知乎小说错误("search", category, status, code)
    if not isinstance(payload.get("data"), list):
        raise 知乎小说错误("search", "invalid_response", status)
    paging = payload.get("paging")
    if paging is not None and not isinstance(paging, dict):
        raise 知乎小说错误("search", "invalid_response", status)
    return payload


def _知乎搜索卡片(item):
    """只接纳真实小说章节，不把回答、商品或合集名称当成作者。"""
    if not isinstance(item, dict):
        return None
    wrapped = item.get("object")
    card = wrapped if isinstance(wrapped, dict) else item
    if card.get("commodity_type") != "paid_column_chapter":
        return None
    body = card.get("body")
    if not isinstance(body, dict):
        return None
    title = _清理文本(body.get("title"))
    if not title:
        return None
    value = card.get("url")
    if not isinstance(value, str) or len(value) > 16384:
        return None
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if (parsed.scheme != "https" or parsed.netloc not in ("www.zhihu.com", "zhihu.com")
            or parsed.fragment or parsed.username is not None or parsed.password is not None):
        return None
    match = re.fullmatch(r"/market/paid_column/([1-9][0-9]{7,29})/section/([1-9][0-9]{7,29})/?", parsed.path)
    if match is None:
        return None
    column_id, section_id = match.groups()
    identity = card.get("commodity_id")
    if type(identity) is int:
        identity = str(identity)
    if not isinstance(identity, str) or identity != section_id:
        return None
    url = "https://www.zhihu.com/market/paid_column/" + column_id + "/section/" + section_id
    # body.authors[].name 当前返回“来自「合集名称」”，不是作品作者。
    return {"book_id": column_id, "column_id": column_id, "section_id": section_id,
            "title": title, "author": "未知", "status": "未知", "url": url, "source": url}


def _知乎搜索下一页(value, query, current_offset):
    from urllib.parse import parse_qs, urljoin
    if not isinstance(value, str) or not value or len(value) > 16384:
        raise 知乎小说错误("search", "invalid_response")
    if any(ord(char) <= 32 or ord(char) == 127 for char in value):
        raise 知乎小说错误("search", "invalid_response")
    try:
        parsed = urlsplit(urljoin("https://api.zhihu.com/search", value))
        fields = parse_qs(parsed.query, keep_blank_values=True)
    except ValueError:
        raise 知乎小说错误("search", "invalid_response") from None
    if (parsed.scheme != "https" or parsed.netloc != "api.zhihu.com"
            or parsed.path != "/search" or parsed.fragment
            or parsed.username is not None or parsed.password is not None
            or fields.get("q") != [query] or fields.get("t") != ["km_general"]):
        raise 知乎小说错误("search", "invalid_response")
    offsets = fields.get("offset")
    if (not isinstance(offsets, list) or len(offsets) != 1
            or not re.fullmatch(r"[0-9]{1,10}", offsets[0])
            or int(offsets[0]) <= current_offset):
        raise 知乎小说错误("search", "invalid_response")
    return parsed.geturl(), int(offsets[0])


async def 搜索小说(关键词: str, *, 需要数量: int = 20, 配置=None,
                   截止时间: float | None = None) -> list:
    """以同一次独立游客签名搜索盐选小说；不读取个人账号或正文。"""
    from urllib.parse import urlencode
    if not _服务运行:
        raise 知乎小说错误("search", "service_stopped")
    if (not isinstance(关键词, str) or not 关键词.strip() or len(关键词) > 500
            or type(需要数量) is not int or not 1 <= 需要数量 <= 100):
        raise 知乎小说错误("search", "invalid_input")
    query = 关键词.strip()
    if re.search(r"https?(?::|%3a|&#0*58;)", query, flags=re.I):
        raise 知乎小说错误("search", "invalid_input")
    deadline = time.monotonic() + 10
    if 截止时间 is not None:
        if type(截止时间) not in (int, float) or not _知乎_client_math.isfinite(截止时间):
            raise 知乎小说错误("search", "invalid_input")
        deadline = min(deadline, float(截止时间))
    cancelled = threading.Event()
    revision = _知乎搜索修订
    service_epoch = _服务代次
    current_task = asyncio.current_task()
    _在途操作.add(current_task)
    result = _知乎搜索结果()

    def incomplete(failure):
        result.incomplete = True
        result.failure_category = failure.category
        result.http_status = failure.http_status
        result.code = failure.code
        result.source = failure.source
        result.retry_after = failure.retry_after
        for row in result:
            row["_search_incomplete"] = True
        return result

    def check():
        _知乎公开取消检查()
        if (not _服务运行 or cancelled.is_set() or revision is not _知乎搜索修订
                or service_epoch is not _服务代次):
            raise asyncio.CancelledError()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise 知乎小说错误("search", "total_timeout")
        return remaining

    def execute():
        check()
        context = _取可复用知乎公开上下文()
        client = context._client
        direct = context._direct
        # 记住未包装的原始直连，供会话登记与后续复用使用。
        context._原始直连 = direct

        def bounded(url, data, headers, timeout):
            remaining = check()
            # 只有本次搜索客户端放宽到2MiB，游客初始化及其他客户端仍用原上限。
            session = client._http_session
            if session is None:
                # 复用缓存会话时客户端可能未持有共享 HTTP 会话，直接按原超时发送。
                return direct(url, data, headers, min(float(timeout), remaining, 4.0))
            old_limit = session._limit
            old_reader = session._read_limited
            request_deadline = min(deadline, time.monotonic() + float(timeout), time.monotonic() + 4.0)

            def read_limited(response, response_headers):
                value = response_headers.get("Content-Length")
                if isinstance(value, str) and value.isascii() and value.isdigit() and int(value) > session._limit:
                    raise _知乎_http_session__ResponseTooLarge("response exceeds byte limit")
                chunks, total = [], 0
                reader = getattr(response, "read1", None) or response.read
                raw_socket = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
                while True:
                    remaining_read = min(check(), request_deadline - time.monotonic())
                    if remaining_read <= 0:
                        raise 知乎小说错误("search", "total_timeout")
                    if raw_socket is not None and raw_socket.fileno() >= 0:
                        raw_socket.settimeout(remaining_read)
                    chunk = reader(min(65536, session._limit + 1 - total))
                    if not chunk:
                        return b"".join(chunks)
                    total += len(chunk)
                    if total > session._limit:
                        raise _知乎_http_session__ResponseTooLarge("response exceeds byte limit")
                    chunks.append(chunk)

            is_search = urlsplit(url).path in ("/search", "/search_v3")
            if is_search:
                session._limit = 2 * 1024 * 1024
            session._read_limited = read_limited
            try:
                return direct(url, data, headers, min(float(timeout), remaining, 4.0))
            finally:
                session._limit = old_limit
                session._read_limited = old_reader

        context._direct = bounded
        client.timeout = min(4.0, check())
        try:
            transport = client._signed_reader_transport()
        except Exception as error:
            _丢弃知乎公开游客会话(context)
            raise _知乎搜索固定错误(error) from None
        _登记知乎公开游客会话(context)
        url = "https://api.zhihu.com/search?" + urlencode([
            ("q", query), ("offset", 0), ("t", "km_general")])
        offset, seen_urls, seen_books = 0, set(), set()
        while True:
            try:
                remaining = check()
                if url in seen_urls:
                    raise 知乎小说错误("search", "invalid_response")
                seen_urls.add(url)
                status, raw = transport(url, None, {"Accept": "application/json"}, remaining)
                check()
                payload = _知乎搜索响应(status, raw)
                result.raw_card_count += len(payload["data"])
                novel_cards = 0
                valid_novel_cards = 0
                for item in payload["data"]:
                    card = item.get("object") if isinstance(item, dict) and isinstance(item.get("object"), dict) else item
                    if isinstance(card, dict) and card.get("commodity_type") == "paid_column_chapter":
                        novel_cards += 1
                    row = _知乎搜索卡片(item)
                    if row is None:
                        continue
                    valid_novel_cards += 1
                    identity = row["column_id"], row["section_id"]
                    if identity not in seen_books:
                        seen_books.add(identity)
                        result.append(row)
                if novel_cards and not valid_novel_cards:
                    raise 知乎小说错误("search", "invalid_response", status)
                if len(result) >= 需要数量:
                    del result[需要数量:]
                    return result
                paging = payload.get("paging") or {}
                is_end = paging.get("is_end")
                if is_end is not None and type(is_end) is not bool:
                    raise 知乎小说错误("search", "invalid_response", status)
                if is_end is True:
                    return result
                next_value = paging.get("next")
                if not next_value:
                    if is_end is False:
                        raise 知乎小说错误("search", "invalid_response", status)
                    return result
                url, offset = _知乎搜索下一页(next_value, query, offset)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                failure = _知乎搜索固定错误(error)
                if failure.http_status in (401, 403, 429):
                    # 会话被拒时丢弃缓存，下一次重新建立游客。
                    _丢弃知乎公开游客会话(context)
                if not result:
                    raise failure from None
                # 部分页保留原拒绝冷却；这次已收集的卡片仍交给调用方显示。
                refusal = getattr(_知乎公开线程上下文, "metadata_refusal", None)
                if refusal is not None:
                    failure.http_status, failure.source, failure.retry_after = refusal
                    _知乎公开线程上下文.metadata_refusal = None
                return incomplete(failure)
    try:
        try:
            async with asyncio.timeout(max(0.001, deadline - time.monotonic())):
                return await _公开调用("search", execute, _取消事件=cancelled)
        except TimeoutError:
            failure = 知乎小说错误("search", "total_timeout")
            if result:
                return incomplete(failure)
            raise failure from None
    finally:
        cancelled.set()
        _在途操作.discard(current_task)


# 删除更旧版本已经停用的搜索池引用，当前入口不再使用旧线程/游客。
for _旧找书属性 in (
    "_搜索书目", "_知乎搜索作用域", "_执行知乎公开搜索", "_知乎搜索状态",
    "_知乎搜索代次", "_知乎搜索作用域上限", "_知乎搜索拒绝冷却秒数",
    "_知乎_client_urlencode", "math", "_知乎_content_SearchPresetMsgUpload",
    "_知乎_content__quote_search_preset_writer_string",
    "_知乎_content_serialize_search_preset_uploads", "_知乎_content_serialize_search_preset_upload_body",
    "_知乎_content_serialize_search_preset_request_body",
):
    globals().pop(_旧找书属性, None)
del _旧找书属性


# ===== 知乎小说：统一下载、缓存与交付 =====
import sys as _知乎下载_sys
_知乎下载_旧模块 = _知乎下载_sys.modules.get(__package__ + '.盐言小说')
_知乎下载_旧状态 = vars(_知乎下载_旧模块) if _知乎下载_旧模块 is not None else {}
import asyncio as _知乎下载_asyncio
import gzip as _知乎下载_gzip
import hashlib as _知乎下载_hashlib
import html as _知乎下载_html
import json as _知乎下载_json
import math as _知乎下载_math
import re as _知乎下载_re
import time as _知乎下载_time
from html.parser import HTMLParser as _知乎下载_HTMLParser
from pathlib import Path as _知乎下载_Path
from typing import Any as _知乎下载_Any, AsyncIterator as _知乎下载_AsyncIterator, Iterable as _知乎下载_Iterable
from urllib.parse import unquote as _知乎下载_unquote, urlsplit as _知乎下载_urlsplit
import aiohttp as _知乎下载_aiohttp
import weakref as _知乎下载_weakref
from yarl import URL as _知乎下载_URL
try:
    from astrbot.api import logger as _知乎下载_logger
except Exception:
    import logging as _知乎下载_logging
    _知乎下载_logger = _知乎下载_logging.getLogger(__name__)
try:
    from 功能文件.管理功能.网盘功能 import 百度网盘 as _知乎下载_百度网盘
except Exception:
    _知乎下载_百度网盘 = None
try:
    from 功能文件.管理功能.网盘功能 import 小说网盘 as _知乎下载_小说网盘
except Exception:
    _知乎下载_小说网盘 = None
from 功能文件.管理功能.基础功能.数据存储 import 文件缓存 as _知乎下载_文件缓存工具
from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用 as _知乎下载_创建平台同步调用, 创建平台缓存调用 as _知乎下载_创建平台缓存调用
_知乎下载__平台同步调用 = _知乎下载_创建平台同步调用('盐言')
_知乎下载__平台缓存调用 = _知乎下载_创建平台缓存调用('盐言', _知乎下载_文件缓存工具.删除小说缓存文件)
from 功能文件.管理功能.小说功能.功能.文本处理 import 去除章节正文重复标题 as _知乎下载_去除章节正文重复标题, 格式化小说字数 as _知乎下载_格式化小说字数
_知乎下载_外部提取地址 = 'http://154.12.91.167:17324/extract'
_知乎下载_知乎分享提取地址 = 'http://103.236.77.248:32838/fetch'
_知乎下载_请求超时秒数 = 20
_知乎下载_正文提取总超时秒数 = 90
_知乎下载_正文提取读取超时秒数 = 75
_知乎下载_盐言查询缓存 = globals().get('_知乎下载_盐言查询缓存', _知乎下载_旧状态.get('盐言查询缓存', {}))
_知乎下载_盐言查询锁 = globals().get('_知乎下载_盐言查询锁', _知乎下载_旧状态.get('盐言查询锁', {}))
_知乎下载_盐言查询下次时间 = globals().get('_知乎下载_盐言查询下次时间', _知乎下载_旧状态.get('盐言查询下次时间', {}))
_知乎下载_盐言查询拒绝冷却 = globals().get('_知乎下载_盐言查询拒绝冷却', _知乎下载_旧状态.get('盐言查询拒绝冷却', {}))
_知乎下载_盐言正文请求锁 = globals().get('_知乎下载_盐言正文请求锁')
if _知乎下载_盐言正文请求锁 is None:
    _知乎下载_盐言正文请求锁 = _知乎下载_weakref.WeakValueDictionary()
_知乎下载_盐言查询最短间隔 = 3
_知乎下载_盐言查询缓存秒数 = 300
_知乎下载_盐言访问拒绝冷却秒数 = 600

class _知乎下载__盐言查询错误(RuntimeError):

    def __init__(self, 分类: str, http状态: int=0, *, 来源: str='remote', 剩余秒数: int=0):
        self.分类, self.http状态 = (分类, http状态)
        self.来源 = 来源 if 来源 in {'remote', 'error_cache', 'channel_cooldown'} else 'remote'
        self.剩余秒数 = max(0, min(_知乎下载_盐言访问拒绝冷却秒数, int(剩余秒数)))
        super().__init__(f'HTTP {http状态}' if http状态 else '盐言查询暂不可用')

def _知乎下载__盐言超时分类(异常: BaseException) -> str:
    for 类名, 分类 in (('ConnectionTimeoutError', 'connect_timeout'), ('SocketTimeoutError', 'read_timeout'), ('ServerTimeoutError', 'server_timeout')):
        类型 = getattr(_知乎下载_aiohttp, 类名, None)
        if 类型 is not None and isinstance(异常, 类型):
            return 分类
    return 'total_timeout'

async def _知乎下载__盐言低频读取(session, 地址: str | _知乎下载_URL, 键: tuple, 通道: str, *, headers: dict, params=None, 上限: int=8 * 1024 * 1024, timeout: _知乎下载_aiohttp.ClientTimeout | None=None, _发前检查=None) -> bytes:
    查询锁 = (_知乎下载_盐言正文请求锁.setdefault(键, _知乎下载_asyncio.Lock())
           if 通道 == 'extract' else _知乎下载_盐言查询锁.setdefault(通道, _知乎下载_asyncio.Lock()))
    async with 查询锁:
        if _发前检查 is not None:
            await _发前检查()
        当前 = _知乎下载_time.monotonic()
        for 旧键, 项 in list(_知乎下载_盐言查询缓存.items()):
            if 项['expires'] <= 当前:
                _知乎下载_盐言查询缓存.pop(旧键, None)
        缓存 = _知乎下载_盐言查询缓存.get(键)
        if 缓存:
            if 'error' in 缓存:
                raise _知乎下载__盐言查询错误(*缓存['error'], 来源='error_cache', 剩余秒数=_知乎下载_math.ceil(缓存['expires'] - 当前))
            return 缓存['body']
        拒绝范围 = (通道, _知乎下载_urlsplit(str(地址)).hostname or '')
        for 冷却键 in (通道, 拒绝范围):
            冷却 = _知乎下载_盐言查询拒绝冷却.get(冷却键)
            if 冷却 and 冷却[0] > 当前:
                raise _知乎下载__盐言查询错误('http_' + str(冷却[1]), 冷却[1], 来源='channel_cooldown', 剩余秒数=_知乎下载_math.ceil(冷却[0] - 当前))
            if 冷却:
                _知乎下载_盐言查询拒绝冷却.pop(冷却键, None)
        if 通道 != 'extract':
            等待 = _知乎下载_盐言查询下次时间.get(通道, 0) - 当前
            if 等待 > 0:
                await _知乎下载_asyncio.sleep(等待)
            _知乎下载_盐言查询下次时间[通道] = _知乎下载_time.monotonic() + _知乎下载_盐言查询最短间隔
        # 排队和等待可能跨越账号切换；身份失败不能缓存成正文服务错误。
        if _发前检查 is not None:
            await _发前检查()
        try:
            请求参数 = {'timeout': timeout} if timeout is not None else {}
            async with session.get(地址, headers=headers, params=params, allow_redirects=False, **请求参数) as response:
                if response.status != 200:
                    raise _知乎下载__盐言查询错误('http_' + str(response.status), response.status)
                原始 = bytearray()
                async for 分块 in response.content.iter_chunked(65536):
                    原始.extend(分块)
                    if len(原始) > 上限:
                        raise _知乎下载__盐言查询错误('response_too_large')
            内容 = bytes(原始)
        except _知乎下载_asyncio.CancelledError:
            raise
        except Exception as exc:
            状态 = exc.http状态 if isinstance(exc, _知乎下载__盐言查询错误) else 0
            分类 = exc.分类 if isinstance(exc, _知乎下载__盐言查询错误) else _知乎下载__盐言超时分类(exc) if isinstance(exc, TimeoutError) else 'http_client_error' if isinstance(exc, _知乎下载_aiohttp.ClientError) else 'query_failed'
            if 状态 in {403, 429}:
                _知乎下载_盐言查询拒绝冷却[通道 if 状态 == 429 else 拒绝范围] = (_知乎下载_time.monotonic() + _知乎下载_盐言访问拒绝冷却秒数, 状态)
            while len(_知乎下载_盐言查询缓存) >= 16:
                _知乎下载_盐言查询缓存.pop(next(iter(_知乎下载_盐言查询缓存)))
            _知乎下载_盐言查询缓存[键] = {'expires': _知乎下载_time.monotonic() + (600 if 状态 in {403, 429} else 60), 'error': (分类, 状态)}
            raise _知乎下载__盐言查询错误(分类, 状态, 剩余秒数=_知乎下载_盐言访问拒绝冷却秒数 if 状态 in {403, 429} else 0) from exc
        else:
            while _知乎下载_盐言查询缓存 and (len(_知乎下载_盐言查询缓存) >= 16 or sum((len(x.get('body', b'')) for x in _知乎下载_盐言查询缓存.values())) + len(内容) > 16 * 1024 * 1024):
                _知乎下载_盐言查询缓存.pop(next(iter(_知乎下载_盐言查询缓存)))
            _知乎下载_盐言查询缓存[键] = {'expires': _知乎下载_time.monotonic() + _知乎下载_盐言查询缓存秒数, 'body': 内容}
            return 内容

class _知乎下载__盐言正文未就绪(RuntimeError):
    pass
_知乎下载_小说缓存目录 = _知乎下载_文件缓存工具.小说缓存目录
_知乎下载_文件声明 = '声明：本文件由机器人自动整理生成，仅供个人学习交流和临时阅读使用。内容版权归原作者及相关平台所有，请勿用于商业用途或二次传播。如喜欢本书，请支持正版。'
_知乎下载_链接正则 = _知乎下载_re.compile('https?://(?:story\\.zhihu\\.com/manuscript/paid_column/[0-9]{8,30}/[0-9]{8,30}|www\\.zhihu\\.com/market/paid_column/[0-9]{8,30}/section/[0-9]{8,30}|zhuanlan\\.zhihu\\.com/p/[0-9]{1,30})(?![0-9A-Za-z_/-])(?:\\?[^\\s\'\\"<>，。；;！!]*)?', _知乎下载_re.I)
_知乎下载_允许主机 = {'story.zhihu.com', 'zhuanlan.zhihu.com', 'www.zhihu.com'}
_知乎下载_知乎分享链接正则 = _知乎下载_re.compile('https?://[^\\s\'\\"<>，。；;！!]+', _知乎下载_re.I)
_知乎下载_正文键 = {'content', 'body', 'html', 'text', 'markdown', 'richtext', 'rich_text', 'answercontent', 'answer_content', 'articlecontent', 'article_content', 'paidcontent', 'paid_content', '正文', '内容', '文章内容', '回答内容'}
_知乎下载_标题键 = {'title', 'name', 'questiontitle', 'question_title', 'articletitle', 'article_title', 'contenttitle', 'content_title', 'booktitle', 'book_title', 'columntitle', 'column_title', '标题', '名称', '问题标题', '文章标题'}

class _知乎下载__正文HTML解析器(_知乎下载_HTMLParser):

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.片段: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {'br', 'p', 'div', 'section', 'article', 'li', 'blockquote', 'h1', 'h2', 'h3', 'h4'}:
            self.片段.append('\n')

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {'p', 'div', 'section', 'article', 'li', 'blockquote', 'h1', 'h2', 'h3', 'h4'}:
            self.片段.append('\n')

    def handle_data(self, data: str) -> None:
        self.片段.append(data)

def _知乎下载__规范键(值: _知乎下载_Any) -> str:
    return _知乎下载_re.sub('[\\s_\\-]', '', str(值 or '').strip().lower())

def _知乎下载__展开JSON文本(值: _知乎下载_Any) -> _知乎下载_Any:
    if not isinstance(值, str):
        return 值
    文本 = 值.strip()
    if 文本[:1] not in {'{', '['}:
        return 值
    try:
        return _知乎下载_json.loads(文本)
    except (TypeError, ValueError, _知乎下载_json.JSONDecodeError):
        return 值

def _知乎下载_清理正文(值: _知乎下载_Any) -> str:
    if 值 is None:
        return ''
    if isinstance(值, (dict, list, tuple)):
        return _知乎下载__内容值转文本(值)
    文本 = _知乎下载_html.unescape(str(值)).replace('\\r\\n', '\n').replace('\\n', '\n')
    文本 = _知乎下载_re.sub('<script[\\s\\S]*?</script>|<style[\\s\\S]*?</style>|<title[\\s\\S]*?</title>', '', 文本, flags=_知乎下载_re.I)
    if '<' in 文本 and '>' in 文本:
        解析器 = _知乎下载__正文HTML解析器()
        try:
            解析器.feed(文本)
            文本 = ''.join(解析器.片段)
        except Exception:
            文本 = _知乎下载_re.sub('<[^>]+>', '', 文本)
    文本 = _知乎下载_html.unescape(文本).replace('\u200b', '').replace('\ufeff', '')
    行列表: list[str] = []
    for 行 in 文本.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        行 = _知乎下载_re.sub('[ \\t\\u3000]+', ' ', 行).strip()
        if 行列表 and (not 行) and (not 行列表[-1]):
            continue
        行列表.append(行)
    return '\n'.join(行列表).strip()

def _知乎下载__内容值转文本(值: _知乎下载_Any, 深度: int=0) -> str:
    if 深度 > 12 or 值 is None:
        return ''
    值 = _知乎下载__展开JSON文本(值)
    if isinstance(值, str):
        return _知乎下载_清理正文(值)
    if isinstance(值, (list, tuple)):
        部分 = [_知乎下载__内容值转文本(项目, 深度 + 1) for 项目 in 值]
        return '\n\n'.join((项目 for 项目 in 部分 if 项目)).strip()
    if isinstance(值, dict):
        for 键 in ('text', 'content', 'body', 'html', 'value', '正文', '内容', 'paragraphs', 'blocks', 'nodes', 'children'):
            if 键 in 值:
                文本 = _知乎下载__内容值转文本(值.get(键), 深度 + 1)
                if 文本:
                    return 文本
        子项 = 值.get('children') or 值.get('blocks') or 值.get('nodes')
        if isinstance(子项, (list, tuple)):
            return _知乎下载__内容值转文本(子项, 深度 + 1)
    return ''

def _知乎下载__遍历对象(根: _知乎下载_Any, 最大深度: int=10) -> _知乎下载_Iterable[tuple[_知乎下载_Any, int]]:
    待处理: list[tuple[_知乎下载_Any, int]] = [(根, 0)]
    已访问: set[int] = set()
    while 待处理:
        当前, 深度 = 待处理.pop()
        if 当前 is None or 深度 > 最大深度:
            continue
        if isinstance(当前, (dict, list, tuple)):
            标识 = id(当前)
            if 标识 in 已访问:
                continue
            已访问.add(标识)
        yield (当前, 深度)
        当前 = _知乎下载__展开JSON文本(当前)
        if isinstance(当前, dict):
            待处理.extend(((值, 深度 + 1) for 值 in 当前.values()))
        elif isinstance(当前, (list, tuple)):
            待处理.extend(((值, 深度 + 1) for 值 in 当前))

def _知乎下载__字段值(根: _知乎下载_Any, 目标键: set[str], *, 最长: bool=False) -> _知乎下载_Any:
    目标键 = {_知乎下载__规范键(键) for 键 in 目标键}
    候选: list[_知乎下载_Any] = []
    for 当前, _深度 in _知乎下载__遍历对象(根):
        if not isinstance(当前, dict):
            continue
        for 键, 值 in 当前.items():
            if _知乎下载__规范键(键) in 目标键 and 值 not in (None, '', [], {}):
                候选.append(值)
    if not 候选:
        return None
    if 最长:
        return max(候选, key=lambda 项: len(_知乎下载__内容值转文本(项)))
    return 候选[0]

def _知乎下载__解压响应(原始: bytes) -> bytes:
    if 原始.startswith(b'\x1f\x8b'):
        try:
            return _知乎下载_gzip.decompress(原始)
        except OSError:
            return 原始
    return 原始

def _知乎下载__解析响应对象(原始: bytes) -> _知乎下载_Any:
    原始 = _知乎下载__解压响应(原始)
    文本 = 原始.decode('utf-8', 'replace').lstrip('\ufeff\n\r\t ')
    try:
        return _知乎下载_json.loads(文本)
    except (TypeError, ValueError, _知乎下载_json.JSONDecodeError):
        return 文本


def _知乎下载_解析字数(值: _知乎下载_Any) -> int:
    if isinstance(值, bool):
        return 0
    if isinstance(值, (int, float)):
        return max(0, int(值))
    文本 = _知乎下载_清理正文(值).replace(',', '').replace('，', '')
    if not 文本:
        return 0
    匹配 = _知乎下载_re.search('(\\d+(?:\\.\\d+)?)\\s*(万|千)?', 文本)
    if not 匹配:
        return 0
    数值 = float(匹配.group(1))
    if 匹配.group(2) == '万':
        数值 *= 10000
    elif 匹配.group(2) == '千':
        数值 *= 1000
    return max(0, int(数值))

def _知乎下载_解析盐言章节正文(原始: bytes, 默认标题: str='') -> dict[str, str]:
    根对象 = _知乎下载__解析响应对象(原始)
    if isinstance(根对象, dict):
        代码 = 根对象.get('code')
        if 代码 not in (None, 0, '0'):
            raise RuntimeError('盐言正文接口返回错误')
    正文值 = _知乎下载__字段值(根对象, _知乎下载_正文键, 最长=True)
    正文 = _知乎下载__内容值转文本(正文值)
    if not 正文 and isinstance(根对象, str):
        正文 = _知乎下载_清理正文(根对象)
    if len(正文) < 2:
        raise RuntimeError('知乎章节正文为空')
    if 正文.rstrip('。.!！') == '正在补录中，请次日查看':
        raise _知乎下载__盐言正文未就绪('知乎章节正文尚未就绪')
    来源标题 = _知乎下载_清理正文(_知乎下载__字段值(根对象, _知乎下载_标题键))
    if 来源标题 in {'链接查阅', '文章详情', '知乎文章', '未知标题'}:
        来源标题 = ''
    标题 = 来源标题 or _知乎下载_清理正文(默认标题) or '知乎章节'
    return {'title': 标题, 'content': 正文, 'source_title': 来源标题}

def _知乎下载__规范盐言章节标题(值: _知乎下载_Any) -> str:
    """用于校验正文来源标题，忽略空白和常见标题分隔符。"""
    文本 = _知乎下载_清理正文(值)
    return _知乎下载_re.sub('[\\s\\W_]+', '', 文本, flags=_知乎下载_re.UNICODE).lower()

def _知乎下载__盐言章节标题候选(值: _知乎下载_Any) -> set[str]:
    标题 = _知乎下载__规范盐言章节标题(值)
    if not 标题:
        return set()
    候选 = {标题}
    去序号 = _知乎下载_re.sub('^(?:第)?\\d+(?:章|节|篇)?', '', 标题)
    if 去序号:
        候选.add(去序号)
    return 候选

def _知乎下载_盐言章节标题一致(期望标题: _知乎下载_Any, 来源标题: _知乎下载_Any) -> bool:
    """判断提取结果显式标题是否仍指向详情中的同一文章。"""
    期望候选 = _知乎下载__盐言章节标题候选(期望标题)
    来源候选 = _知乎下载__盐言章节标题候选(来源标题)
    return bool(期望候选 and 来源候选 and 期望候选 & 来源候选)

def _知乎下载__校验并固定盐言章节标题(结果: dict[str, str], 章节标题: str) -> dict[str, str]:
    """拒绝标题明确错配的正文，并始终使用当前文章详情标题写入 TXT。"""
    来源标题 = _知乎下载_清理正文(结果.pop('source_title', ''))
    详情标题 = _知乎下载_清理正文(章节标题)
    if 来源标题 and 详情标题 and (not _知乎下载_盐言章节标题一致(详情标题, 来源标题)):
        raise RuntimeError('知乎章节正文标题不匹配')
    if 详情标题:
        结果['title'] = 详情标题
    return 结果

async def _知乎下载__请求外部提取(
    session: _知乎下载_aiohttp.ClientSession, 业务编号: str, 章节编号: str, *,
    _资格检查: Callable,
) -> bytes:
    _公开书号(业务编号, "chapter")
    _公开书号(章节编号, "chapter")
    raw = await _知乎下载__盐言低频读取(
        session, _知乎下载_外部提取地址, ('extract', 业务编号, 章节编号), 'extract',
        params={'q': 业务编号, 'a': 章节编号},
        headers={'Accept': 'application/json,text/plain,*/*', 'User-Agent': 'mantoubot/yanyan'},
        timeout=_知乎下载_aiohttp.ClientTimeout(
            total=_知乎下载_正文提取总超时秒数, connect=10, sock_connect=8,
            sock_read=_知乎下载_正文提取读取超时秒数),
        _发前检查=_资格检查)
    await _资格检查()
    return raw

def _知乎下载__盐言错误分类(异常: BaseException, 深度: int=0) -> str:
    """生成不含请求地址、响应正文或分享凭据的有限错误分类。"""
    if isinstance(异常, _知乎下载__盐言查询错误):
        return 异常.分类
    if isinstance(异常, _知乎下载_asyncio.TimeoutError):
        return _知乎下载__盐言超时分类(异常)
    if isinstance(异常, _知乎下载_aiohttp.ClientResponseError):
        return f'http_{int(异常.status)}'
    if isinstance(异常, _知乎下载_aiohttp.ClientError):
        return 'http_client_error'
    if 深度 < 5:
        原因 = getattr(异常, '__cause__', None) or getattr(异常, '__context__', None)
        if 原因 is not None and 原因 is not 异常:
            return _知乎下载__盐言错误分类(原因, 深度 + 1)
    文本 = str(异常 or '')
    状态码 = _知乎下载_re.fullmatch('HTTP\\s+(\\d{3})', 文本, _知乎下载_re.I)
    if 状态码:
        return f'http_{状态码.group(1)}'
    固定分类 = {'盐言正文接口返回错误': 'provider_rejected', '知乎章节正文为空': 'body_empty', '知乎章节正文尚未就绪': 'body_pending', '知乎章节正文标题不匹配': 'title_mismatch', '知乎章节正文不完整': 'body_incomplete', '知乎章节正文获取失败': 'body_fetch_failed', '知乎章节详情请求失败': 'header_fetch_failed', '盐言链接参数不完整': 'link_fields_missing'}
    return 固定分类.get(文本, type(异常).__name__)

async def _知乎下载__获取单章正文(
    session: _知乎下载_aiohttp.ClientSession, 业务编号: str, 章节: dict[str, _知乎下载_Any], *,
    _资格检查: Callable,
) -> dict[str, str]:
    章节编号, 章节标题 = 章节["id"], 章节["title"]
    原始 = await _知乎下载__请求外部提取(
        session, 业务编号, 章节编号, _资格检查=_资格检查)
    结果 = _知乎下载__校验并固定盐言章节标题(
        _知乎下载_解析盐言章节正文(原始, 章节标题), 章节标题)
    # 只取正文和用于一致性校验的标题，不接受第三方详情或资源编号回填。
    return {'id': 章节编号, 'section_id': 章节编号, 'title': 章节标题, 'content': 结果['content']}


async def _知乎下载__下载盐言专栏(
    session: _知乎下载_aiohttp.ClientSession, 书籍: dict[str, _知乎下载_Any], *,
    _资格检查: Callable,
) -> dict[str, _知乎下载_Any]:
    async def 读取章节(目录章节):
        try:
            章节 = await _知乎下载__获取单章正文(
                session, 书籍['column_id'], 目录章节, _资格检查=_资格检查)
        except _知乎下载__盐言正文未就绪:
            return None
        正文 = 章节.get('content', '')
        if 章节.get('section_id') != 目录章节['id'] or not _知乎下载_去除章节正文重复标题(目录章节['title'], 正文).strip():
            raise _知乎下载__盐言查询错误('body_incomplete')
        return 章节
    结果 = await _按知乎目录并发(书籍['chapters'], 读取章节)
    正文章节 = [章节 for 章节 in 结果 if 章节 is not None]
    跳过章数 = len(结果) - len(正文章节)
    if not 正文章节 and 跳过章数:
        raise _知乎下载__盐言正文未就绪('知乎章节正文尚未就绪')
    return {**书籍, 'chapters': 正文章节, 'pending_chapter_count': 跳过章数}


def _知乎下载__创建盐言会话() -> _知乎下载_aiohttp.ClientSession:
    timeout = _知乎下载_aiohttp.ClientTimeout(total=_知乎下载_请求超时秒数, sock_connect=8, sock_read=15)
    connector = _知乎下载_aiohttp.TCPConnector(limit=100, limit_per_host=100, ttl_dns_cache=300)
    session = _知乎下载_aiohttp.ClientSession(
        timeout=timeout, connector=connector, cookie_jar=_知乎下载_aiohttp.DummyCookieJar(),
        trust_env=False)
    if hasattr(session, '_retry_connection'):
        session._retry_connection = False
    return session

def _知乎下载__知乎App链接来源(来源: str) -> str:
    if not _知乎下载__是知乎分享提取链接(来源):
        return 来源
    内链 = _知乎下载_urlsplit(来源).query[4:]
    for _ in range(2):
        if 内链.lower().startswith('https://'):
            break
        内链 = _知乎下载_unquote(内链)
    return 内链

async def _知乎下载__解析盐言下载来源(来源: str) -> tuple[str, _知乎下载_Any]:
    原分享 = _知乎下载__知乎App链接来源(来源)
    原分享 = 解包知乎公开链接(原分享) or 原分享
    已解析结果 = await 转换知乎小说链接(原分享)
    书号, 章节号 = _校验知乎书籍转换(已解析结果)
    实际来源 = (f'https://story.zhihu.com/manuscript/paid_column/{书号}/{章节号}'
                if 章节号 else f'https://www.zhihu.com/xen/market/remix/paid_column/{书号}')
    return 实际来源, 已解析结果


async def 获取知乎正文(来源: str, 配置: _知乎下载_Any=None, *,
                 _交付校验: list | None=None) -> dict[str, _知乎下载_Any]:
    # 固定本次账号与会员状态；公开查询和正文下载期间不静默切换通道。
    无账号绑定 = {}
    snapshot = await 获取知乎VIP登录态(
        配置, _严格=True, _无账号绑定=无账号绑定, _允许非VIP=True)

    async def 校验正文资格():
        try:
            if snapshot is None:
                await _校验知乎无账号(无账号绑定, 配置)
            elif snapshot["is_vip"] is True:
                await _校验快照(snapshot, 配置)
            else:
                await _校验知乎非VIP(snapshot, 配置)
        except Exception as error:
            raise _固定错误("scope", error) from None

    if _交付校验 is not None:
        # 只留在本次调用栈，不放入书籍、缓存或续传元数据。
        _交付校验.append(校验正文资格)
    _, 已解析结果 = await _知乎下载__解析盐言下载来源(来源)
    书籍 = await 获取知乎公开书籍(已解析结果)
    if snapshot is not None and snapshot["is_vip"] is True:
        return await _读取知乎VIP书籍(书籍, snapshot, 配置)
    await 校验正文资格()
    async with _知乎下载__创建盐言会话() as session:
        结果 = await _知乎下载__下载盐言专栏(
            session, 书籍, _资格检查=校验正文资格)
    await 校验正文资格()
    return 结果

def 获取知乎小说回复流(event: _知乎下载_Any, 命令文本: str, 配置: _知乎下载_Any=None) -> _知乎下载_AsyncIterator[str] | None:
    来源 = _知乎下载_提取直接盐言来源(命令文本) or _知乎下载_提取事件盐言来源(event)
    if not 来源:
        return None
    return 生成下载回复流(event, 来源, 配置)

async def _知乎下载__交付盐言书籍(event: _知乎下载_Any, 书籍: dict[str, _知乎下载_Any], 配置: _知乎下载_Any=None, *,
                           _交付前检查=None) -> _知乎下载_AsyncIterator[str]:
    章节 = list(书籍.get('chapters') or [])
    跳过章数 = 书籍.get('pending_chapter_count', 0)
    预期章数 = len(章节) + 跳过章数
    if _交付前检查 is not None:
        await _交付前检查()
    yield _知乎下载_格式化下载提示(书籍)
    文件名, 文件内容 = await _知乎下载__平台同步调用(_知乎下载_生成小说文件内容, 书籍)
    if _交付前检查 is not None:
        await _交付前检查()
    _知乎下载_logger.info(f"知乎小说章节下载完成：业务编号={书籍.get('column_id')}, 成功={len(章节)}, 补录跳过={跳过章数}, 总数={预期章数}, 字数={书籍.get('word_count')}, 文件大小={len(文件内容)}")
    发送结果 = await _知乎下载_准备发送文本文件(
        event, 文件名, 文件内容, 配置, 书名=书籍.get('title'), 作者=书籍.get('author'),
        _交付前检查=_交付前检查)
    源缓存路径 = 发送结果.get('source_cache_path')
    if 发送结果.get('sent'):
        _知乎下载_启动百度后台上传并清理(配置, 源缓存路径, 文件名)
        return
    降级文本 = str(发送结果.get('fallback_text') or '')
    if 降级文本:
        try:
            if _交付前检查 is not None:
                await _交付前检查()
        except BaseException:
            _知乎下载_删除缓存(源缓存路径)
            raise
        try:
            yield 降级文本
        finally:
            _知乎下载_启动百度后台上传并清理(配置, 源缓存路径, 文件名)
        return
    yield '文件发送失败，请稍后再试'

async def 生成下载回复流(event: _知乎下载_Any, 来源: str, 配置: _知乎下载_Any=None) -> _知乎下载_AsyncIterator[str]:
    开始 = _知乎下载_time.monotonic()
    阶段 = 'app_request'
    知乎小说 = __import__('sys').modules[__name__]
    try:
        交付校验 = []
        书籍 = await 获取知乎正文(来源, 配置, _交付校验=交付校验)
        阶段 = 'delivery'
        async for 回复 in _知乎下载__交付盐言书籍(
                event, 书籍, 配置, _交付前检查=交付校验[0]):
            yield 回复
    except _知乎下载__盐言正文未就绪:
        _知乎下载_logger.info('知乎小说正文正在补录中，请次日查看：状态=body_pending')
        yield '正文正在补录中，请次日查看'
    except Exception as exc:
        if isinstance(exc, _知乎下载__盐言查询错误) and exc.http状态 in {403, 429}:
            写日志 = _知乎下载_logger.warning if exc.来源 == 'remote' else _知乎下载_logger.debug
            写日志('知乎小说请求暂缓：stage=%s, category=%s, http_status=%d, source=%s, retry_after=%d', 阶段, exc.分类, exc.http状态, exc.来源, exc.剩余秒数)
            yield ('当前访问受限，请稍后再试' if exc.http状态 == 403 else '请求较多，请稍后再试')
            return
        获取诊断 = getattr(locals().get('知乎小说'), '获取知乎请求错误诊断', None)
        诊断 = 获取诊断(exc, fallback_stage=阶段) if callable(获取诊断) else {}
        日志阶段 = 诊断.get('stage')
        日志分类 = 诊断.get('category')
        if 诊断.get('http_status') in {403, 429}:
            来源 = 诊断.get('source', 'remote')
            写日志 = _知乎下载_logger.warning if 来源 == 'remote' else _知乎下载_logger.debug
            写日志(
                '知乎小说请求暂缓：stage=%s, category=%s, http_status=%d, code=%s, source=%s, retry_after=%s',
                日志阶段, 日志分类, 诊断['http_status'], 诊断.get('code'),
                来源, 诊断.get('retry_after'))
            yield ('当前访问受限，请稍后再试' if 诊断['http_status'] == 403 else '请求较多，请稍后再试')
            return
        _知乎下载_logger.warning(
            '知乎小说下载失败：阶段=%s, 请求阶段=%s, 错误类型=%s, 底层错误类型=%s, 错误分类=%s, 身份原因=%s, HTTP状态=%s, 业务码=%s, 业务状态=%s, 耗时毫秒=%d',
            日志阶段 if 日志阶段 and 日志阶段 != 'unknown' else 阶段,
            诊断.get('request_stage', 'unknown'), 诊断.get('error_type', 'Exception'),
            诊断.get('source_error_type', 'Exception'),
            日志分类 if 日志分类 and 日志分类 != 'unknown' else _知乎下载__盐言错误分类(exc),
            诊断.get('identity_reason') or 'none',
            诊断.get('http_status') if 诊断.get('http_status') is not None else 'none',
            诊断.get('code') if 诊断.get('code') is not None else 'none',
            诊断.get('business_status') if 诊断.get('business_status') is not None else 'none',
            max(0, int((_知乎下载_time.monotonic() - 开始) * 1000)))
        提示 = {
            'account_disabled': '知乎账号已停用，请先在后台启用',
            'vip_required': '当前知乎账号未通过会员校验，无法下载正文',
            'unsupported_resource': '转换结果不是受支持的知乎书籍链接，未取得有效书号',
            'account_changed': '知乎账号状态已变化，请重新发送链接',
            'service_stopped': '知乎服务正在停止，请稍后重试',
        }
        yield 提示.get(日志分类, '知乎账号会员状态暂时无法核验，请稍后重试'
                      if 日志阶段 == 'vip_check' else '下载失败 请重试')

def _知乎下载_生成小说文件内容(书籍: dict[str, _知乎下载_Any]) -> tuple[str, bytes]:
    书名 = str(书籍.get('title') or '知乎文章').strip()
    作者 = str(书籍.get('author') or '未知').strip()
    章节 = 书籍.get('chapters') or []
    if not 章节 or any((not str(项目.get('content') or '').strip() for 项目 in 章节)):
        raise RuntimeError('知乎章节正文不完整')
    行列表 = [_知乎下载_文件声明, '', f'名称：{书名}', f'作者：{作者}', f"状态：{书籍.get('status') or '完结'}", f"字数：{_知乎下载_格式化字数(书籍.get('word_count'))}", f"书籍ID：{书籍.get('column_id') or 书籍.get('question_id') or '未知'}", f'章节数：{len(章节)}', '']
    简介 = str(书籍.get('intro') or '').strip()
    if 简介:
        行列表.extend(['简介：', 简介, ''])
    for 序号, 项目 in enumerate(章节, 1):
        标题 = str(项目.get('title') or f'第{序号}节').strip()
        正文 = _知乎下载_去除章节正文重复标题(标题, 项目.get('content'))
        if not 正文:
            continue
        行列表.extend([标题, '', 正文, ''])
    文本 = '\n'.join(行列表).replace('\r\n', '\n').replace('\r', '\n')
    return (_知乎下载_生成小说文件名(书籍), 文本.replace('\n', '\r\n').encode('utf-8'))

def _知乎下载_生成小说文件名(书籍: dict[str, _知乎下载_Any]) -> str:
    状态原值 = str(书籍.get('status') or '')
    状态 = '完结' if '完' in 状态原值 else '连载' if '连载' in 状态原值 else '未知'
    return f"[{状态}]书名：{_知乎下载_清理文件名(书籍.get('title') or '知乎文章')} 作者：{_知乎下载_清理文件名(书籍.get('author') or '未知')}.txt"

def _知乎下载_格式化下载提示(书籍: dict[str, _知乎下载_Any]) -> str:
    行列表 = [f"书名：{书籍.get('title') or '未知'}", f"作者：{书籍.get('author') or '未知'}", f"状态：{书籍.get('status') or '完结'}", f"章节：{len(书籍.get('chapters') or [])} 章", f"字数：{_知乎下载_格式化字数(书籍.get('word_count'))}"]
    跳过章数 = 书籍.get('pending_chapter_count', 0)
    if 跳过章数:
        行列表.append(f'已跳过 {跳过章数} 章（正文正在补录中）')
    行列表.extend(['', '正在下载中请稍等.....'])
    return '\n'.join(行列表)

def _知乎下载_格式化字数(值: _知乎下载_Any) -> str:
    显示值 = _知乎下载_格式化小说字数(值)
    return 显示值 if 显示值 != '未知' else _知乎下载_格式化小说字数(_知乎下载_解析字数(值))

async def _知乎下载_准备发送文本文件(event: _知乎下载_Any, 文件名: str, 文件内容: bytes, 配置: _知乎下载_Any=None, *,
                          书名: _知乎下载_Any='', 作者: _知乎下载_Any='', _交付前检查=None) -> dict[str, _知乎下载_Any]:
    缓存路径 = await _知乎下载__平台缓存调用(_知乎下载_写入缓存, 文件名, 文件内容)
    if _知乎下载_小说网盘 is None:
        _知乎下载_删除缓存(缓存路径)
        return {'sent': False, 'fallback_text': '', 'source_cache_path': None, 'error': '网盘模块未加载'}
    try:
        if _交付前检查 is not None:
            await _交付前检查()
        上传结果 = await _知乎下载_小说网盘.上传小说并获取分享链接(配置, 缓存路径, 文件名)
        if not 上传结果.get('success'):
            _知乎下载_logger.warning(f"知乎小说主网盘上传失败：文件={文件名}, 错误={type(上传结果.get('error')).__name__}")
            _知乎下载_删除缓存(缓存路径)
            return {'sent': False, 'fallback_text': '', 'source_cache_path': None, 'error': '上传失败'}
        if _交付前检查 is not None:
            await _交付前检查()
        完成结果 = await _知乎下载_小说网盘.发送小说下载结果(event, 书名, 作者, 上传结果)
        if 完成结果.get('sent'):
            return {'sent': True, 'fallback_text': '', 'source_cache_path': 缓存路径, 'error': ''}
        降级文本 = str(完成结果.get('fallback_text') or '')
        if 降级文本:
            return {'sent': False, 'fallback_text': 降级文本, 'source_cache_path': 缓存路径, 'error': ''}
        _知乎下载_删除缓存(缓存路径)
        return {'sent': False, 'fallback_text': '', 'source_cache_path': None, 'error': '发送失败'}
    except (_知乎下载_asyncio.CancelledError, 知乎小说错误):
        _知乎下载_删除缓存(缓存路径)
        raise
    except Exception as exc:
        _知乎下载_logger.warning(f'知乎小说主网盘上传异常：文件={文件名}, 错误={type(exc).__name__}')
        _知乎下载_删除缓存(缓存路径)
        return {'sent': False, 'fallback_text': '', 'source_cache_path': None, 'error': '上传异常'}

def _知乎下载_启动百度后台上传并清理(配置: _知乎下载_Any, 源缓存路径: _知乎下载_Any, 文件名: str) -> None:
    if not 源缓存路径:
        return

    async def _任务() -> None:
        try:
            if _知乎下载_百度网盘 is not None:
                await _知乎下载_百度网盘.后台上传小说文件(配置, 源缓存路径, 文件名)
        except Exception as exc:
            _知乎下载_logger.warning(f'知乎小说百度后台上传异常：文件={文件名}, 错误={type(exc).__name__}')
        finally:
            _知乎下载_删除缓存(源缓存路径)
    try:
        _知乎下载_asyncio.create_task(_任务())
    except RuntimeError:
        _知乎下载_删除缓存(源缓存路径)

def _知乎下载_写入缓存(文件名: str, 文件内容: bytes) -> _知乎下载_Path:
    for _缓存写入重试 in range(1000):
        try:
            _知乎下载_小说缓存目录.mkdir(parents=True, exist_ok=True)
            基础名 = _知乎下载_Path(_知乎下载_清理文件名(文件名)).name or '知乎文章.txt'
            if not 基础名.lower().endswith('.txt'):
                基础名 += '.txt'
            路径 = _知乎下载_小说缓存目录 / 基础名
            for 序号 in range(1000):
                候选 = 路径 if 序号 == 0 else _知乎下载_小说缓存目录 / f'{路径.stem}_{序号}{路径.suffix}'
                if not 候选.exists():
                    _知乎下载_文件缓存工具.独占写入小说缓存(候选, 文件内容)
                    _知乎下载_文件缓存工具.标记小说缓存正在使用(候选)
                    return 候选
            raise RuntimeError('下载缓存文件过多')
        except _知乎下载_文件缓存工具.小说缓存文件已存在:
            continue
    raise RuntimeError('小说缓存文件名冲突')

def _知乎下载_删除缓存(路径: _知乎下载_Any) -> None:
    if not 路径:
        return
    _知乎下载_文件缓存工具.删除小说缓存文件(路径)

def _知乎下载_清理文件名(值: _知乎下载_Any) -> str:
    文本 = _知乎下载_re.sub('[\\\\/:*?\\"<>|]+', '_', str(值 or '').strip())
    return 文本[:80] or '知乎文章'

def _知乎下载_解析知乎文章编号(来源: str) -> str:
    try:
        地址 = _知乎下载_urlsplit(来源)
        匹配 = _知乎下载_re.fullmatch('/p/([0-9]{1,30})/?', 地址.path)
        if 地址.scheme.lower() in {'http', 'https'} and 地址.netloc.lower() == 'zhuanlan.zhihu.com' and 匹配:
            return 匹配.group(1)
    except ValueError:
        pass
    return ''


def _知乎下载_解析盐言编号(来源: str) -> tuple[str, str]:
    try:
        地址 = _知乎下载_urlsplit(来源)
        if 地址.scheme.lower() not in {'http', 'https'}:
            return ('', '')
    except ValueError:
        return ('', '')
    主机 = 地址.netloc.lower()
    if 主机 == 'story.zhihu.com':
        匹配 = _知乎下载_re.fullmatch('/manuscript/paid_column/([0-9]{8,30})/([0-9]{8,30})/?', 地址.path)
    elif 主机 == 'www.zhihu.com':
        匹配 = _知乎下载_re.fullmatch('/market/paid_column/([0-9]{8,30})/section/([0-9]{8,30})/?', 地址.path)
    else:
        return ('', '')
    return (匹配.group(1), 匹配.group(2)) if 匹配 else ('', '')

def _知乎下载__是盐言链接(值: str) -> bool:
    if _知乎下载__知乎分享提取来源(值):
        return True
    try:
        地址 = _知乎下载_urlsplit(值)
    except ValueError:
        return False
    主机 = (地址.hostname or '').lower().strip('.')
    return 主机 in _知乎下载_允许主机 and bool(_知乎下载_解析盐言编号(值)[0] or _知乎下载_解析知乎文章编号(值))

def _知乎下载__解析知乎盐言专栏编号(值: str) -> str:
    if len(值) > 16384 or _知乎下载_re.search('\\s', 值):
        return ''
    try:
        地址 = _知乎下载_urlsplit(值)
    except ValueError:
        return ''
    if 地址.scheme.lower() != 'https' or 地址.netloc.lower() != 'www.zhihu.com':
        return ''
    匹配 = _知乎下载_re.fullmatch('/xen/market/remix/paid_column/([0-9]{8,30})/?', 地址.path)
    return 匹配.group(1) if 匹配 else ''

def _知乎下载__是知乎原始分享链接(值: str) -> bool:
    if len(值) > 16384 or _知乎下载_re.search('\\s', 值):
        return False
    try:
        地址 = _知乎下载_urlsplit(值)
        return 地址.scheme.lower() == 'https' and 地址.netloc.lower() in {'soia.zhihu.com', 'oia.zhihu.com'} and (地址.path == '/km_paid_content/share') and (not 地址.fragment)
    except ValueError:
        return False

def _知乎下载__是知乎分享提取链接(值: str) -> bool:
    """仅接受指定服务包装的知乎分享地址，不拆分或重写实际请求参数。"""
    if len(值) > 16384 or _知乎下载_re.search('\\s', 值):
        return False
    try:
        地址 = _知乎下载_urlsplit(值)
        if 地址.scheme.lower() != 'http' or 地址.netloc.lower() != '103.236.77.248:32838' or 地址.path != '/fetch' or 地址.fragment:
            return False
        if not 地址.query.startswith('url='):
            return False
        内链 = 地址.query[4:]
        if any((_知乎下载_unquote(项.split('=', 1)[0]).lower() == 'url' for 项 in 内链.split('&')[1:])):
            return False
        for _ in range(2):
            if 内链.lower().startswith('https://'):
                break
            内链 = _知乎下载_unquote(内链)
        return _知乎下载__是知乎原始分享链接(内链)
    except ValueError:
        return False

def _知乎下载__知乎分享提取来源(来源: str) -> str:
    if _知乎下载__是知乎分享提取链接(来源):
        return 来源
    if _知乎下载__是知乎原始分享链接(来源):
        包装地址 = _知乎下载_知乎分享提取地址 + '?url=' + 来源
        return 包装地址 if _知乎下载__是知乎分享提取链接(包装地址) else ''
    return ''


def _知乎下载_提取盐言链接(值: _知乎下载_Any) -> str:
    if 值 is None:
        return ''
    if isinstance(值, dict):
        值 = list(值.values())
    候选专栏页 = ''
    if isinstance(值, (list, tuple, set)):
        for 子值 in 值:
            结果 = _知乎下载_提取盐言链接(子值)
            if not 结果:
                continue
            if not _知乎下载__解析知乎盐言专栏编号(结果):
                return 结果
            if not 候选专栏页:
                候选专栏页 = 结果
        return 候选专栏页
    文本 = _知乎下载_html.unescape(str(值)).replace('\\/', '/')
    原文本 = 文本
    知乎小说 = __import__('sys').modules[__name__]
    for 次数 in range(3):
        for 匹配 in _知乎下载_知乎分享链接正则.finditer(文本):
            链接 = 匹配.group(0).rstrip('`)]}>，。；;！!')
            try:
                是官方包装 = (_知乎下载_urlsplit(链接).hostname or '').lower() == 'link.zhihu.com'
            except ValueError:
                是官方包装 = False
            if 是官方包装:
                内层来源 = 知乎小说.解包知乎公开链接(链接)
                有效来源 = 知乎小说.提取知乎小说来源(内层来源) or (内层来源 if _知乎下载_解析知乎文章编号(内层来源) else '')
                if 有效来源:
                    if not _知乎下载__解析知乎盐言专栏编号(有效来源):
                        return 有效来源
                    if not 候选专栏页:
                        候选专栏页 = 有效来源
                文本 = 文本.replace(匹配.group(0), ' ', 1)
                continue
            if _知乎下载__知乎分享提取来源(链接):
                return 链接
            专栏候选 = 链接.partition('](')[0]
            if not 候选专栏页 and _知乎下载__解析知乎盐言专栏编号(专栏候选):
                候选专栏页 = 专栏候选
            if not _知乎下载__是盐言链接(链接) and (not 知乎小说.提取知乎小说来源(链接)):
                文本 = 文本.replace(匹配.group(0), ' ', 1)
        if 次数 == 2:
            break
        解码 = _知乎下载_unquote(文本)
        if 解码 == 文本:
            break
        文本 = 解码
    for 匹配 in _知乎下载_链接正则.finditer(文本):
        链接 = 匹配.group(0).rstrip('`)]}>，。；;！!')
        if _知乎下载__是盐言链接(链接):
            return 链接
    if 候选专栏页:
        return 候选专栏页
    小说来源 = 知乎小说.提取知乎小说来源(原文本)
    if 小说来源:
        return 小说来源
    文章来源 = 知乎小说.解包知乎公开链接(原文本)
    return 文章来源 if _知乎下载_解析知乎文章编号(文章来源) else ''

def _知乎下载_提取直接盐言来源(命令文本: _知乎下载_Any) -> str | None:
    链接 = _知乎下载_提取盐言链接(命令文本)
    return 链接 or None

def _知乎下载_提取事件盐言来源(event: _知乎下载_Any) -> str | None:
    对象列表 = [event, getattr(event, 'message_obj', None)]
    for 对象 in 对象列表:
        if 对象 is None:
            continue
        for 字段名 in ('message_str', 'raw_message', 'message', 'raw_data', 'data'):
            链接 = _知乎下载_提取盐言链接(getattr(对象, 字段名, None) if not isinstance(对象, dict) else 对象.get(字段名))
            if 链接:
                return 链接
    return None

# 旧分享服务只保留输入链接识别，热重载后也不得再调用第三方转换/详情。
for _旧下载入口 in (
    "获取知乎VIP书籍", "_知乎下载_解析盐言章节详情", "_知乎下载__请求盐言章节详情",
    "_知乎下载__读取盐言专栏目录", "_知乎下载__准备盐言分享章节书籍",
    "_知乎下载__下载盐言分享章节", "_知乎下载__请求知乎分享提取书籍",
    "_知乎下载__请求知乎专栏文章", "_知乎下载__知乎分享来源摘要",
    "_知乎下载__准备盐言下载来源", "_知乎未固定快照",
    "_知乎下载_章节详情地址模板", "_知乎下载_盐言目录地址模板",
    "_知乎下载_盐言目录页大小", "_知乎下载_盐言目录章节上限",
    "_知乎下载_盐言网页请求头", "_知乎下载__解析盐言作者",
):
    globals().pop(_旧下载入口, None)
del _旧下载入口
