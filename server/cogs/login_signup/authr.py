import json
#import mysql.connector

fake_users ={
    "admin":"1234",
}

def sign_up(account,password):
    #將使用者輸入的資料會進來
    account = (account or "").strip()
    password = password or ""
    #如果查資料庫已經有就說註冊過不在紀錄
    if not account or not password:
        return{"ok":False,"msg":"account can't be empty"}
    if account in fake_users:
        return {"ok":False,"msg":"account already exist"}
    fake_users[account] = password
    return {"ok":True,"msg":"sign up success"}
           
    
    #有的話就存到mysql
   
        
def sign_in(account,password):
    #如果吻合回傳ok否則就失敗
    account = (account or "").strip()
    password = password or ""
    if account not in fake_users or fake_users[account] != password:
        return {"ok": False, "msg": "帳號或密碼錯誤"}

    return {"ok": True, "msg": f"歡迎 {account} 登入成功"}
        
if __name__ == "__main__":
    # 直接跑這支檔案時做快速測試（被 main_sever.py import 時不會執行這段）~~~~~~~~~~
    print(sign_up("test01", "abcd"))
    print(sign_up("test01", "abcd"))  # 重複註冊應失敗
    print(sign_in("test01", "abcd"))  # 應成功
    print(sign_in("test01", "wrong"))  # 密碼錯應失敗