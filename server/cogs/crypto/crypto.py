import asyncio
import base64
import hashlib
import os 
import re
from cryptography.exceptions import InvalidSignature,InvalidTag
from cryptography.hazmat.primitives import hashes,hmac,padding
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def generate_hash(text:str,algo:str ="sha256") -> str:
    algo = (algo or "sha256").strip().lower()
    if algo == "sha256":
        digest = hashes.Hash(hashes.SHA256())
    elif algo == "sha512":
        digest = hashes.Hash(hashes.SHA512())
    elif algo == "md5":
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    else:
        raise ValueError(f"Not support hashlib:{algo}")
    
    digest.update(text.encode('utf-8'))
    return digest.finalize().hex()
def base64_encode(text:str)->str:
    return base64.b64encode(text.encode('utf-8')).decode('utf-8')

def base64_decode(b64_text:str) -> str:
    try:
        return base64.b64decode(b64_text.encode('utf-8'),validate=True).decode('utf-8')
    except Exception:
        raise ValueError("worng format for base64,can't decode for'utf-8' ")
    
def check_password_strength(password:str)->dict:
    checks ={
        "uppercase":bool(re.search(r"[A-Z]",password)),
        "lowercase":bool(re.search(r"[a-z]",password)),
        "length_8":len(password)>=8,
        "digit":bool(re.search(r"[0-9]",password)),
    }
    score = sum(checks.values())
    return{
        "strong":score == 4,
        "score":score,
        "details":checks,
    }
    
def derive_key(password:str,salt:bytes,algo:str="sha256",key_length:int=32)->bytes:
    algo=algo.lower()
    if algo == "sha256":
        hashes_algo = hashes.SHA256()
    elif algo == "sha512":
        hashes_algo =hashes.SHA512()
    else:
        raise ValueError(f"not supported KDF algo:{algo}")
    
    kdf = PBKDF2HMAC(
        algorithm=hashes_algo,
        length=key_length,
        salt=salt,
        iterations=600_000,
        
    )
    return kdf.derive(password.encode('utf-8'))

def _encrypt_sync(plaintext:str,password:str,mode:str="cbc")->dict:
    mode = (mode or"cbc").strip().lower()
    salt =os.urandom(16)
    key_length = 64 if mode =="cbc"else 32
    long_key = derive_key(password,salt,algo="sha256",key_length=key_length)
    enc_key = long_key[:32]
    plaintext_bytes = plaintext.encode('utf-8')
    
    result ={
        "mode":mode,
        "salt":salt.hex()
    }
    
    if mode == "ecb":
        padder = padding.PKCS7(128).padder()
        padded = padder.update(plaintext_bytes)+padder.finalize()
        cipher = Cipher(algorithms.AES(enc_key),modes.ECB())
        encryptor =cipher.encryptor()
        ciphertext = encryptor.update(padded)+encryptor.finalize()
        result["ciphertext"]=ciphertext.hex()
    elif mode == "cbc":
        mac_key = long_key[32:]
        iv = os.urandom(16)
        padder = padding.PKCS7(128).padder()
        padded = padder.update(plaintext_bytes) + padder.finalize()
        cipher = Cipher(algorithms.AES(enc_key), modes.CBC(iv))
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(padded) + encryptor.finalize()

        h = hmac.HMAC(mac_key, hashes.SHA256())
        h.update(iv + ciphertext)
        result["iv"] = iv.hex()
        result["ciphertext"] = ciphertext.hex()
        result["mac_tag"] = h.finalize().hex()

    elif mode == "gcm":
        nonce = os.urandom(12)
        cipher = Cipher(algorithms.AES(enc_key), modes.GCM(nonce))
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(plaintext_bytes) + encryptor.finalize()
        result["nonce"] = nonce.hex()
        result["ciphertext"] = ciphertext.hex()
        result["tag"] = encryptor.tag.hex()

    elif mode == "ctr":
        iv = os.urandom(16)
        cipher = Cipher(algorithms.AES(enc_key), modes.CTR(iv))
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(plaintext_bytes) + encryptor.finalize()
        result["iv"] = iv.hex()
        result["ciphertext"] = ciphertext.hex()

    else:
        raise ValueError(f"不支援的加密模式: {mode}")

    return result

def _decrypt_sync(encrypted_data:dict,password:str)->str:
    if not isinstance(encrypted_data,dict):
        raise ValueError("encrypted_data must be JSON's file")
    try:
        mode = encrypted_data["mode"].strip().lower()
        salt = bytes.fromhex(encrypted_data["salt"])
        ciphertext = bytes.fromhex(encrypted_data["ciphertext"])
    except KeyError as e:
        raise ValueError(f"cipher_data leak data:{e}")
    except ValueError:
        raise ValueError("salt or ciphertext illegal hex format")
    key_length = 64 if mode =="cbc"else 32
    long_key = derive_key(password,salt,algo="sha256",key_length=key_length)
    enc_key = long_key[:32]
    
    try:
        if mode == "ecb":
            cipher = Cipher(algorithms.AES(enc_key), modes.ECB())
            decryptor = cipher.decryptor()
            padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
            unpadder = padding.PKCS7(128).unpadder()
            plaintext_bytes = unpadder.update(padded_plaintext) + unpadder.finalize()
            return plaintext_bytes.decode("utf-8")

        elif mode == "cbc":
            mac_key = long_key[32:]
            iv = bytes.fromhex(encrypted_data["iv"])
            mac_tag = bytes.fromhex(encrypted_data["mac_tag"])

            h = hmac.HMAC(mac_key, hashes.SHA256())
            h.update(iv + ciphertext)
            h.verify(mac_tag)

            cipher = Cipher(algorithms.AES(enc_key), modes.CBC(iv))
            decryptor = cipher.decryptor()
            padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
            unpadder = padding.PKCS7(128).unpadder()
            plaintext_bytes = unpadder.update(padded_plaintext) + unpadder.finalize()
            return plaintext_bytes.decode("utf-8")

        elif mode == "gcm":
            nonce = bytes.fromhex(encrypted_data["nonce"])
            tag = bytes.fromhex(encrypted_data["tag"])
            cipher = Cipher(algorithms.AES(enc_key), modes.GCM(nonce, tag))
            decryptor = cipher.decryptor()
            plaintext_bytes = decryptor.update(ciphertext) + decryptor.finalize()
            return plaintext_bytes.decode("utf-8")

        elif mode == "ctr":
            iv = bytes.fromhex(encrypted_data["iv"])
            cipher = Cipher(algorithms.AES(enc_key), modes.CTR(iv))
            decryptor = cipher.decryptor()
            plaintext_bytes = decryptor.update(ciphertext) + decryptor.finalize()
            return plaintext_bytes.decode("utf-8")

        else:
            raise ValueError(f"not supported decoding mode: {mode}")

    except (InvalidTag, InvalidSignature):
        raise ValueError(f"{mode.upper()} valid fail,cipher error or crypto has been changed")
    except UnicodeDecodeError:
        raise ValueError("decrpyted fail：password error，can't back to access words")
async def handle_crypto_request(payload:dict)->dict:
    action = (payload.get("action")or "").strip().lower()
    
    try:
        if action =="encrypt":
            plaintext = payload.get("plaintext") or payload.get("text") or ""
            password = payload.get("password") or ""
            mode = payload.get("mode") or "cbc"
            if not isinstance(plaintext,str)or not isinstance(password,str) or not password:
                return {"ok":False,"msg":"plaintext and key can't be empty"}
            data = await asyncio.to_thread(_encrypt_sync,plaintext,password, mode)
            return {"ok":True,"msg":f"AES-{mode.upper()}加密成功","data":data}
        elif action == "decrypt":
            encrypted_data =payload.get("data") or payload.get("encrypted_data")
            password = payload.get("password") or ""
            if not isinstance(password,str) or not password:
                return {"ok":False,"msg":"decrypted cipher can't be empty"}
            plaintext = await asyncio.to_thread(_decrypt_sync,encrypted_data,password)
            return {"ok":True,"msg":"decrypted success","plaintext":plaintext}
        elif action == "hash":
            text = payload.get("text") or ""
            algo = payload.get("algo") or "sha256"
            if not isinstance(text,str) or not text:
                return {"ok":False,"msg":"hashlib text can't be empty"}
            digest = generate_hash(text,algo)
            return {"ok":True,"msg":"hash success","algo":algo.lower(),"digest":digest}
        elif action == "base64_encode":
            text = payload.get("text") or ""
            if not isinstance(text,str):
                return {"ok":False,"msg":"must be String"}
            return {"ok":True,"msg":"Base64 encrypted success","result":base64_encode(text)}
        elif action == "base64_decode":
            text = payload.get("text") or ""
            if not isinstance(text,str):
                return {"ok":False,"msg":"must be string"}
            return {"ok":True,"msg":"Base64 decrypted success","result":base64_decode(text)}
        elif action == "check_strength":
            password = payload.get("password") or ""
            if not isinstance(password,str):
                return {"ok":False,"msg":"password must be string"}
            return {"ok": True, "msg": "password strength check success", **check_password_strength(password)}
        else: 
            return{"ok": False, "msg": f"not supported encrypted action:{action}"}
        
    except ValueError as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:
        return {"ok": False, "msg": f"decryted or encryted fail: {e}"}
            