import os, re, json, time, urllib.parse, uuid, hmac, base64, hashlib, secrets, sqlite3, subprocess, html, threading, tempfile, urllib.request
from argon2 import PasswordHasher
from fastapi import FastAPI, Request, Form, HTTPException, UploadFile, File
from fastapi.responses import PlainTextResponse, HTMLResponse, RedirectResponse, FileResponse
from pydantic import BaseModel, Field
import verify
from site_lang import SITE_JA, SITE_RU
from globe import GLOBE
import country
import logging
logging.getLogger("uvicorn.access").disabled = True  # 웹·앱 접속 IP를 서버 기록에 남기지 않는다

DB = os.environ.get("VPN_DB", "/var/lib/vpn/vpn.db")
XRAY = os.environ.get("XRAY_CONFIG", "/usr/local/etc/xray/config.json")
RELOAD = os.environ.get("XRAY_RELOAD", "systemctl restart xray")
ph = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
DUMMY = ph.hash(secrets.token_hex(16))
lock = threading.Lock()
fails = {}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

# ---------- 중국어 ----------
SITE_ZH = {
 " KRW": " 韩元", "Coming soon": "即将推出", "1 month": "1个月", "6 months": "6个月", "1 year": "1年", "27% off": "优惠27%", "37% off": "优惠37%",
 "7 days free": "免费试用3个月", "A simple VPN for Android and Windows. No auto-billing.": "适用于安卓和 Windows 的简单 VPN。不自动扣费。",
 "After 7 days": "超过7天", "Android: allow installs from this source when asked. Windows: extract all files, then run Bluepine.exe.": "安卓：按提示允许安装此来源的应用。Windows：解压全部文件后运行 Bluepine.exe。",
 "Choose a plan": "选择套餐", "Connect with<br><u>one button</u>": "一键<br><u>轻松连接</u>", "Connected": "已连接", "Create account": "注册账号", "Data / month": "每月流量",
 "Download": "下载", "Free encrypted DNS app by delistapp. It does not change your IP address.": "delistapp 的免费加密 DNS 应用。不会改变您的 IP 地址。",
 "Full refund": "全额退款", "Get the app": "下载应用", "How": "申请方法", "Japan · Tokyo": "日本 · 东京", "Log in": "登录",
 "Make an ID, download the app, and log in. No payment info needed.": "注册账号、下载应用、登录即可。无需支付信息。", "My account": "我的账号",
 "My account &gt; Payments": "我的账号 &gt; 支付记录", "Notices": "公告", "Pay by Korean bank transfer or USDT. Time is added after we confirm it.": "支持韩国银行转账或 USDT。确认到账后增加使用时长。",
 "Pricing": "价格", "Questions": "常见问题", "Refunds": "退款", "Server locations": "服务器位置", "Sign up": "注册", "Start free": "免费开始", "Support": "客服",
 "Test version, may not connect on every network. Some countries restrict VPN use; check local law first.": "测试版本，部分网络可能无法连接。中国大陆等地区限制使用未经批准的 VPN，请先了解当地法律。",
 "Try it free for 7 days": "免费试用3个月", "Unused days refunded": "按未使用天数退款", "Why": "优势", "Why Bluepine?": "为什么选择 Bluepine？", "Within 7 days of payment": "付款后7天内",
 "Japan": "日本", "Singapore": "新加坡", "USA": "美国", "Ireland": "爱尔兰", "Tokyo": "东京", "Oregon": "俄勒冈", "Dublin": "都柏林",
 "One button": "一个按钮", "No settings to learn.": "无需任何设置。", "Another way when blocked": "被封锁时换条路", "Over 10 connection methods, switched automatically.": "10多种连接方式自动切换。",
 "No auto-billing": "不自动扣费", "You pay only when you choose to.": "只在您想付费时付费。", "Leak check": "泄露检查", "See if your email is in known leaks.": "在应用中检查邮箱是否泄露。",
 "Make an ID": "注册账号", "Press the cloud": "点击云朵", "Free trial": "免费试用", "$0": "¥0", "7 days · 1 device · 20GB": "3个月 · 1台设备 · 每月200GB", "Start": "开始", "Pay": "支付",
 "From $3": "¥25起", "From $12": "¥92.5起", "From $21": "¥155起", "50GB a month": "按每月50GB",
 "Bluepine is in testing": "Bluepine 正在试运行", "7-day free trial is open": "免费试用已开放",
 "How many devices can I use?": "可以用几台设备？", "One by default. Paid users can add up to 4 more, $2 per device per month.": "默认1台。付费用户最多可再加4台，每台每月¥20。",
 "Does it work in China?": "在中国能用吗？", "A test user confirmed it connects on China Mobile, both with the app and a subscription link (2 January 2027). Other networks and dates may differ, so try the free trial first and keep a backup.": "测试用户已在中国移动网络下用应用和订阅链接成功连接（2027年1月2日）。不同网络和时间结果可能不同，请先免费试用，并准备其他联系方式。",
 "Is there an iPhone app?": "有 iPhone 应用吗？", "Not yet. Android and Windows only.": "暂时没有，仅支持安卓和 Windows。",
 "The install is blocked on my phone.": "手机无法安装。", "Android may warn about apps from outside the Play Store. Check the message before you choose to continue.": "安卓可能会对 Play 商店以外的应用发出警告，请确认提示内容后再决定是否继续。",
}
SITE_ZH["Works on China Mobile (tester confirmed)"] = "中国移动网络下连接成功（测试用户确认）"
SIGNUP_ZH = {"This device already made a free trial.": "本设备已经注册过免费试用。",
 "ID: 3-20 letters or numbers.": "账号为3~20位字母或数字。", "Password: at least 8 characters.": "密码至少8位。",
 "One free trial per day.": "每天只能注册一次免费试用。", "Today's free trials are full.": "今天的免费名额已满。", "That ID is taken.": "该账号已存在。"}
# 로그인·내 계정·결제 화면: 한국어 문구를 바꿔 넣는다
PAGE_ZH = """코인 USDT (TRC20)=加密货币 USDT (TRC20)
USDT (TRC20) 받는 주소=USDT (TRC20) 收款地址
TRC20 네트워크로만 보내 주세요. 다른 네트워크로 보내면 돌려받을 수 없어요. 아래에 거래 번호(TXID)를 적고 완료 화면을 올려 주세요.=仅限 TRC20 网络，发错网络无法找回。请在下方填写交易哈希（TXID）并上传完成截图。
거래 번호(TXID) 64자리를 적어 주세요.=请填写64位交易哈希（TXID）。
이미 사용한 거래 번호예요.=该交易哈希已使用过。
입금자 이름 (코인은 TXID)=汇款人姓名（加密货币填 TXID）
구독 링크 전용 (Bluepine 앱은 쓸 수 없어요)=仅订阅链接（不能使用 Bluepine 应用）
앱 없이 더 싸게: 구독 링크 전용=不用应用更便宜：仅订阅链接
앱 포함 이용권 보기=查看含应用的套餐
월 데이터 (GB, 10~1000, 1GB 단위)=每月流量（GB，10~1000，按 1GB 计）
결제 금액=支付金额
코인 주소 복사=复制钱包地址
계좌번호 복사=复制账号
AmneziaWG 설정 파일=AmneziaWG 配置文件
기본=默认
예비 1=备用1
예비 2=备用2
AmneziaWG 앱에서 파일로 가져오세요. 안 붙으면 예비 1, 예비 2 순서로 써 보세요. 한 번에 한 기기에서만 연결돼요. 남에게 주지 마세요.=请在 AmneziaWG 应用中导入文件。如无法连接，请依次尝试备用1、备用2。同一时间只能一台设备连接，请勿外传。
지금 이용권이 끝난 뒤에 종류를 바꿀 수 있어요.=当前套餐到期后才能更换类型。
 보내기"= 付款"
계좌이체=银行转账
대</h2>=台</h2>
Bluepine 내 계정=Bluepine 我的账号
Bluepine 이용권=Bluepine 套餐
계정이 없나요?=还没有账号？
7일 무료로 만들기=免费注册（3个月）
로그인한 기기가 없어요. 앱에서 로그인하면 여기에 보여요.=暂无已登录设备。在应用中登录后会显示在这里。
로그인한 기기=已登录设备
모든 기기 로그아웃=退出所有设备
모든 기기를 로그아웃했어요.=已退出所有设备。
기기를 로그아웃했어요.=已退出该设备。
웹에서 로그아웃=退出网页
로그아웃=退出
아이디 또는 비밀번호가 틀렸어요.=账号或密码错误。
이름 없는 기기=未命名设备
마지막 사용=最后使用
무료 체험 중=免费试用中
이용 중=使用中
정지됨=已停用
만료됨=已过期
일 남음=天剩余
이용 기간 연장=续费
로그인하지 않아도 돼요. 이미 계정이 있으면 아이디를 적고, 없으면 비워 두세요. 새 계정을 바로 만들어 드려요.=无需登录。已有账号请填写账号名；没有账号请留空，系统会自动创建。
아이디와 비밀번호는 지금만 보여요. 꼭 적어 두거나 캡처하세요.=账号和密码只显示这一次，请记录或截图。
Bluepine 앱에도 이 아이디와 비밀번호로 로그인해요.=Bluepine 应用也用此账号和密码登录。
내 계정으로 가기=进入我的账号
없는 아이디예요. 다시 확인해 주세요. 코드는 아직 쓰지 않았어요.=账号不存在，请检查。兑换码尚未使用。
 계정에 코드를 적용했어요!= 账号兑换成功！
아이디 (있는 경우)=账号（如已有）
이용권 코드=兑换码
코드 사용=兑换
코드를 적용했어요!=兑换成功！
없거나 이미 쓴 코드예요.=兑换码无效或已被使用。
이번 달 데이터=本月流量
에 새로 채워져요.=重置流量。
무제한=不限量
구독 링크를 새로 만들었어요.=已生成新的订阅链接。
구독 링크=订阅链接
유료 이용권을 쓰는 중에 만들 수 있어요.=付费套餐使用期间可生成。
유료 이용권을 쓰는 중에만 만들 수 있어요.=仅付费套餐使用期间可生成。
유료 이용권을 쓰는 중에 살 수 있어요.=付费套餐使用期间可购买。
Hiddify·v2rayNG 같은 앱에 넣어 쓰세요. 다른 사람과 나눠 쓰면 링크가 차단돼요. 재발급하면 예전 링크는 끊겨요.=可导入 Hiddify、v2rayNG 等应用。与他人共享会被封停链接。重新生成后旧链接失效。
여러 곳에서 동시에 써서 링크가 차단됐어요. 재발급해 주세요.=链接因多处同时使用已被封停，请重新生成。
링크 만들기=生成链接
재발급=重新生成
기기 추가는 유료 이용권을 쓰는 중에만 살 수 있어요.=仅付费套餐使用期间可购买增加设备。
기기 추가하기=增加设备
기기 추가=增加设备
기기 =设备
대 추가=台（增加）
1대당=每台
앱 받기=下载应用
결제 내역이 없어요.=暂无支付记录。
결제 내역=支付记录
확인 중=确认中
완료=已完成
거절=已拒绝
환불 신청됨=已申请退款
환불 완료=已退款
환불 신청 (지금 약=申请退款（目前约
연락받을 이메일 또는 카톡 ID=联系邮箱或 KakaoTalk ID
신청하기=提交
환불 신청을 받았어요. 남겨 주신 곳으로 연락드릴게요.=已收到退款申请，我们会与您联系。
환불을 신청할 수 없는 결제예요.=该订单无法申请退款。
연락받을 곳을 적어 주세요.=请填写联系方式。
비밀번호를 바꿨어요. 앱에서 다시 로그인해 주세요.=密码已修改，请在应用中重新登录。
비밀번호 변경=修改密码
새 비밀번호는 8자 이상이에요.=新密码至少8位。
현재 비밀번호가 틀렸어요.=当前密码错误。
현재 비밀번호=当前密码
새 비밀번호 (8자 이상)=新密码（至少8位）
변경=修改
받는 계좌=收款账户（韩国银行）
이용권 (기기 1대)=套餐（1台设备）
입금자 이름을 적어 주세요.=请填写汇款人姓名。
입금자 이름=汇款人姓名
이체 완료 화면 캡처 (PNG/JPG, 5MB까지)=转账成功截图（PNG/JPG，5MB以内）
보내기=提交
관리자가 입금을 확인하면 이용 기간이 늘어나요. 캡처는 확인 후 삭제해요. 계좌번호는 가리고 올려도 돼요.=管理员确认到账后延长期限。截图确认后删除，账号部分可以遮挡。
결제는 준비 중이에요.=支付功能准备中。
이용권을 골라 주세요.=请选择套餐。
이미 확인을 기다리는 결제가 있어요.=已有待确认的订单。
접수가 밀려 있어요. 잠시 후 다시 해 주세요.=订单较多，请稍后再试。
파일이 너무 커요. 5MB까지예요.=文件过大，上限5MB。
PNG나 JPG 화면 캡처만 올릴 수 있어요.=只能上传 PNG 或 JPG 截图。
이미 사용한 캡처예요.=该截图已使用过。
접수했어요! 입금을 확인한 뒤 기간을 늘려 드려요.=已收到！确认到账后为您延长期限。
내 계정=我的账号
처음으로=返回首页
아이디=账号
비밀번호=密码
로그인=登录
1개월=1个月
6개월=6个月
1년=1年
이용권=套餐
까지=到期
님=
월 =每月 
원=韩元
비밀번호를 잊었어요=忘记密码
가입할 때나 내 계정에서 이메일을 등록한 계정만 찾을 수 있어요.=只有注册时或在账号页绑定过邮箱的账号才能找回。
아이디와 이메일이 맞으면 번호를 보냈어요. 10분 안에 입력해 주세요.=如果账号和邮箱匹配，验证码已发送。请在10分钟内输入。
메일로 보낸 6자리 번호를 입력해 주세요.=请输入邮件中的6位验证码。
메일로 받은 6자리=邮件中的6位验证码
등록한 이메일=绑定的邮箱
번호 받기=获取验证码
새 비밀번호 (8자 이상)=新密码（至少8位）
비밀번호 바꾸기=修改密码
비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.=密码已修改，请用新密码登录。
번호가 틀렸어요.=验证码错误。
복구 이메일을 등록했어요.=已绑定找回邮箱。
복구 이메일=找回邮箱
등록했어요. 바꾸려면 새 주소를 적어 주세요.=已绑定。如需更换请填写新邮箱。
등록하면 비밀번호를 잊었을 때 찾을 수 있어요. (선택)=绑定后忘记密码时可以找回。（选填）"""
ZH_PAIRS = sorted((line.split("=", 1) for line in PAGE_ZH.split("\n")), key=lambda p: -len(p[0]))

def to_zh(page):
    page = re.sub(r"(\d[\d,]*)<i></i>원", lambda m: yuan(int(m[1].replace(",", "")) + ZH_EXTRA), page)  # 가격표
    page = re.sub(r"(\d[\d,]*)원", lambda m: yuan(int(m[1].replace(",", ""))), page)  # 낸 금액
    for ko, zh in ZH_PAIRS:
        page = page.replace(ko, zh)
    return page.replace("<html lang=ko>", "<html lang=zh-CN>")

@app.middleware("http")
async def chinese_pages(req: Request, call_next):
    """중국어를 고른 사람에게는 로그인·내 계정·결제 화면도 중국어로 보여준다."""
    r = await call_next(req)
    path = req.url.path
    if req.cookies.get("lang") != "zh" or not (path in ("/login", "/pay", "/me") or path.startswith("/me/")) or "text/html" not in r.headers.get("content-type", ""):
        return r
    body = b"".join([chunk async for chunk in r.body_iterator]).decode()
    headers = {k: v for k, v in r.headers.items() if k not in ("content-length", "content-type")}
    return HTMLResponse(to_zh(body), r.status_code, headers)

def q(sql, args=()):
    c = sqlite3.connect(DB, timeout=10); c.row_factory = sqlite3.Row
    try:
        with c:
            return c.execute(sql, args).fetchall()
    finally:
        c.close()

def init():
    q("CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, pw TEXT, uuid TEXT, expires INT, active INT DEFAULT 1, device TEXT, token TEXT, last INT)")
    q("CREATE TABLE IF NOT EXISTS devices(name TEXT, device TEXT, token TEXT, last INT, PRIMARY KEY(name, device))")
    q("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    q("CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, depositor TEXT, at INT, hash TEXT UNIQUE, warn TEXT, status TEXT DEFAULT 'pending')")
    if "months" not in [c["name"] for c in q("PRAGMA table_info(payments)")]:
        q("ALTER TABLE payments ADD COLUMN months INT DEFAULT 1")
    q("CREATE TABLE IF NOT EXISTS trials(device TEXT PRIMARY KEY, name TEXT)")
    if "trial" not in [c["name"] for c in q("PRAGMA table_info(users)")]:
        q("ALTER TABLE users ADD COLUMN trial INT DEFAULT 0")
    if "max_devices" not in [c["name"] for c in q("PRAGMA table_info(users)")]:
        q("ALTER TABLE users ADD COLUMN max_devices INT DEFAULT 1")
        q("INSERT OR IGNORE INTO devices SELECT name, device, token, last FROM users WHERE device IS NOT NULL AND token IS NOT NULL")
    q("CREATE TABLE IF NOT EXISTS admin(id INT PRIMARY KEY, pw TEXT, totp TEXT, last_step INT DEFAULT 0)")
    q("CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY, csrf TEXT, expires INT)")
    q("CREATE TABLE IF NOT EXISTS audit(at INT, action TEXT, name TEXT)")
    q("CREATE TABLE IF NOT EXISTS web(sid TEXT PRIMARY KEY, name TEXT, csrf TEXT, expires INT)")
    q("CREATE TABLE IF NOT EXISTS addons(name TEXT, count INT, until INT)")
    if "label" not in [c["name"] for c in q("PRAGMA table_info(devices)")]:
        q("ALTER TABLE devices ADD COLUMN label TEXT DEFAULT ''")
    if "addon" not in [c["name"] for c in q("PRAGMA table_info(payments)")]:
        q("ALTER TABLE payments ADD COLUMN addon INT DEFAULT 0")
    if "start" not in [c["name"] for c in q("PRAGMA table_info(payments)")]:
        q("ALTER TABLE payments ADD COLUMN start INT")
        q("ALTER TABLE payments ADD COLUMN contact TEXT DEFAULT ''")
    if "extra" not in [c["name"] for c in q("PRAGMA table_info(payments)")]:
        q("ALTER TABLE payments ADD COLUMN extra INT DEFAULT 0")
    if "quota" not in [c["name"] for c in q("PRAGMA table_info(payments)")]:
        q("ALTER TABLE payments ADD COLUMN quota INT DEFAULT 200")
    have = [c["name"] for c in q("PRAGMA table_info(users)")]
    for col, kind in (("used", "INT DEFAULT 0"), ("period", "INT"), ("sub", "TEXT"), ("sub_uuid", "TEXT"), ("blocked", "INT DEFAULT 0"), ("strikes", "INT DEFAULT 0"), ("quota_set", "INT"), ("zh", "INT DEFAULT 0"), ("linkonly", "INT DEFAULT 0"), ("mail", "TEXT")):
        if col not in have: q(f"ALTER TABLE users ADD COLUMN {col} {kind}")
    q("CREATE TABLE IF NOT EXISTS quotas(name TEXT, start INT, end INT, gb INT, pid INT)")
    if "link" not in [r["name"] for r in q("PRAGMA table_info(payments)")]: q("ALTER TABLE payments ADD COLUMN link INT DEFAULT 0")
    q("CREATE TABLE IF NOT EXISTS browsers(hash TEXT PRIMARY KEY, name TEXT, at INT)")  # 무료 체험을 만든 브라우저
    q("CREATE TABLE IF NOT EXISTS codes(hash TEXT PRIMARY KEY, months INT, quota INT, link INT DEFAULT 0, created INT, used_by TEXT, used_at INT)")

# ---------- 월 데이터 한도 ----------
GB = 1_000_000_000
TRIAL_GB, ZH_TRIAL_GB, DEFAULT_GB, MONTH = 20, 200, 200, 30 * 86400

def quota_gb(u):
    """0은 무제한. 관리자가 정한 값이 있으면 그것이 먼저다. 체험은 20GB. 결제한 한도가 겹치면 큰 쪽, 기록이 없는 기존 계정은 200GB."""
    if u["quota_set"] is not None: return u["quota_set"]
    if u["trial"]: return ZH_TRIAL_GB if u["zh"] else TRIAL_GB
    now = int(time.time())
    r = q("SELECT MAX(gb) AS gb FROM quotas WHERE name=? AND start<=? AND end>?", (u["name"], now, now))[0]
    return r["gb"] or DEFAULT_GB

def over(u):
    gb = quota_gb(u)
    return bool(gb) and (u["used"] or 0) >= gb * GB

def usage_text(u):
    gb = quota_gb(u)
    return f"{(u['used'] or 0) / GB:.1f}GB / " + (f"{gb}GB" if gb else "무제한")

def roll_periods():
    now = int(time.time())
    q("UPDATE users SET period=? WHERE period IS NULL", (now,))
    q("UPDATE users SET used=0, period=period+((?-period)/?)*? WHERE ?-period>=?", (now, MONTH, MONTH, now, MONTH))

def allowed():
    """지금 접속해도 되는 계정."""
    return [u for u in q("SELECT rowid AS id, * FROM users WHERE active=1 AND expires>?", (int(time.time()),)) if not over(u)]

def device_limit(u):
    """기본 기기 수에 기간이 남은 기기 추가분을 더한다."""
    extra = q("SELECT COALESCE(SUM(count),0) AS n FROM addons WHERE name=? AND until>?", (u["name"], int(time.time())))[0]["n"]
    return min(u["max_devices"] + extra, 10)

def enforce_limit(u):
    for old in q("SELECT device FROM devices WHERE name=? ORDER BY last DESC, rowid DESC", (u["name"],))[device_limit(u):]:
        q("DELETE FROM devices WHERE name=? AND device=?", (u["name"], old["device"]))

def sha(s): return hashlib.sha256(s.encode()).hexdigest()

def throttle(key):
    now = time.time()
    fails[key] = [t for t in fails.get(key, []) if now - t < 600]
    if len(fails[key]) >= 5:
        raise HTTPException(429, "Too many attempts. Try again in 10 minutes.")

AWG = os.environ.get("AWG_CMD", "awg")

def awg_keys(user_uuid):
    """계정 uuid에서 키를 만든다. 기기 초기화·비번 변경으로 uuid가 바뀌면 키도 바뀐다."""
    from cryptography.hazmat.primitives import serialization as S
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    raw = bytearray(hmac.new(os.environ["AWG_SECRET"].encode(), user_uuid.encode(), hashlib.sha256).digest())
    raw[0] &= 248; raw[31] = (raw[31] & 127) | 64
    pub = X25519PrivateKey.from_private_bytes(bytes(raw)).public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
    return base64.b64encode(bytes(raw)).decode(), base64.b64encode(pub).decode()

def awg_ip(rowid):
    return f"10.66.{rowid // 250 + 1}.{rowid % 250 + 2}"

def has_peer(u):
    return bool(u["device"] or (u["sub"] and not u["blocked"]))

def sync_peers(cmd, iface, ip_of):
    rows = [u for u in allowed() if has_peer(u)]
    want = {awg_keys(r["uuid"])[1]: ip_of(r["id"]) + "/32" for r in rows}
    out = subprocess.run([cmd, "show", iface, "allowed-ips"], check=True, capture_output=True, text=True).stdout
    have = dict(l.split("\t", 1) for l in out.splitlines() if "\t" in l)
    for key in have:
        if key not in want: subprocess.run([cmd, "set", iface, "peer", key, "remove"], check=True)
    for key, ip in want.items():
        if have.get(key) != ip: subprocess.run([cmd, "set", iface, "peer", key, "allowed-ips", ip], check=True)

def sync_awg():
    if os.environ.get("AWG_SECRET"): sync_peers(AWG, "awg0", awg_ip)

# ---------- 일반 WireGuard (키는 AmneziaWG와 같은 방식, 대역만 다르다) ----------
WG = os.environ.get("WG_CMD", "wg")

def wg_public():
    if not os.environ.get("AWG_SECRET"): return None
    try:
        with open(os.environ.get("WG_PUB", "/etc/wireguard/wg0.pub")) as f: return f.read().strip()
    except FileNotFoundError:
        return None

def wg_ip(rowid):
    return awg_ip(rowid).replace("10.66.", "10.67.", 1)

def sync_wg():
    if wg_public(): sync_peers(WG, "wg0", wg_ip)

def wg_info(name):
    if not wg_public(): return None
    r = q("SELECT rowid AS id, uuid FROM users WHERE name=?", (name,))[0]
    return {"privateKey": awg_keys(r["uuid"])[0], "address": wg_ip(r["id"]) + "/32",
            "serverKey": wg_public(), "endpoint": os.environ["VPN_ADDRESS"] + ":51820"}

def awg_info(name):
    if not os.environ.get("AWG_SECRET"): return None
    r = q("SELECT rowid AS id, uuid FROM users WHERE name=?", (name,))[0]
    return {"privateKey": awg_keys(r["uuid"])[0], "address": awg_ip(r["id"]) + "/32",
            "serverKey": os.environ["AWG_PUBLIC_KEY"], "endpoint": os.environ["VPN_ADDRESS"] + ":" + os.environ.get("AWG_PORT", "443"),
            "params": json.loads(os.environ["AWG_PARAMS"])}

def ss_key(psk, user_uuid):
    """Shadowsocks 2022 사용자 키. 서버 키와 계정 uuid에서 만든다."""
    return base64.b64encode(hmac.new(base64.b64decode(psk), user_uuid.encode(), hashlib.sha256).digest()[:16]).decode()

def inbound(inbounds, tag):
    return next((i for i in inbounds if i.get("tag") == tag), None)

def ss_user(name):
    ib = inbound(json.load(open(XRAY))["inbounds"], "ss")
    if not ib: return None
    return ss_key(ib["settings"]["password"], q("SELECT uuid FROM users WHERE name=?", (name,))[0]["uuid"])

# ---------- 사용량과 구독 링크 돌려쓰기 감지 ----------
XRAY_BIN = os.environ.get("XRAY_BIN", "/usr/local/bin/xray")
STATS_API = "127.0.0.1:10085"
SHARE_IPS, SHARE_SECONDS, SEEN_SECONDS = 3, 600, 150
salt = secrets.token_bytes(16)
link_ips, link_since, wg_last = {}, {}, {}  # 접속 주소는 해시로 메모리에만 잠깐 둔다

GEOSITE = os.environ.get("GEOSITE", "/usr/local/share/xray/geosite.dat")

def add_adblock(cfg):
    """광고 도메인을 서버에서 막는다. geosite.dat이 없으면 건드리지 않는다."""
    if not os.path.exists(GEOSITE): return
    for ib in cfg["inbounds"]:  # 도메인을 알아야 막을 수 있다. routeOnly: 목적지는 바꾸지 않는다
        if ib.get("tag") != "api": ib["sniffing"] = {"enabled": True, "destOverride": ["http", "tls", "quic"], "routeOnly": True}
    out = cfg.setdefault("outbounds", [])
    if not out: out.append({"protocol": "freedom"})  # 첫 번째가 기본 출구
    if not any(o.get("tag") == "adblock" for o in out): out.append({"tag": "adblock", "protocol": "blackhole"})
    rules = cfg.setdefault("routing", {}).setdefault("rules", [])
    if not any(r.get("outboundTag") == "adblock" for r in rules):
        rules.append({"type": "field", "domain": ["geosite:category-ads-all"], "outboundTag": "adblock"})

def add_stats(cfg):
    """Xray에 사용량 집계를 켠다. 바뀌었으면 True."""
    before = json.dumps(cfg, sort_keys=True)
    cfg["stats"] = {}
    cfg["api"] = {"tag": "api", "services": ["StatsService"]}
    level = cfg.setdefault("policy", {}).setdefault("levels", {}).setdefault("0", {})
    level.update(statsUserUplink=True, statsUserDownlink=True, statsUserOnline=True)
    if not any(i.get("tag") == "api" for i in cfg["inbounds"]):
        cfg["inbounds"].append({"tag": "api", "listen": "127.0.0.1", "port": 10085, "protocol": "dokodemo-door", "settings": {"address": "127.0.0.1"}})
    rules = cfg.setdefault("routing", {}).setdefault("rules", [])
    if not any(r.get("outboundTag") == "api" for r in rules):
        rules.insert(0, {"type": "field", "inboundTag": ["api"], "outboundTag": "api"})
    add_adblock(cfg)
    return json.dumps(cfg, sort_keys=True) != before

def xray_api(*a):
    r = subprocess.run([XRAY_BIN, "api", a[0], "--server=" + STATS_API, *a[1:]], check=True, capture_output=True, text=True, timeout=10)
    return json.loads(r.stdout or "{}")

def add_endpoints(active, names, ips):
    """AmneziaWG·WireGuard로 방금 통신한 계정의 접속 주소. 나라 확인에만 쓴다("u:")."""
    for cmd, iface in {(c, i) for c, i, _ in active}:
        try: out = subprocess.run([cmd, "show", iface, "endpoints"], check=True, capture_output=True, text=True, timeout=10).stdout
        except Exception: continue
        for line in out.splitlines():
            key, _, end = line.partition("\t")
            if (cmd, iface, key) in active and end != "(none)":
                ips.setdefault("u:" + names[key], []).append(end.rsplit(":", 1)[0])

def collect():
    """이 서버의 (계정별 바이트, 링크별 접속 주소)."""
    usage, ips = {}, {}
    try:
        for st in xray_api("statsquery", "-pattern", "user>>>", "-reset").get("stat", []):
            email = st["name"].split(">>>")[1]
            if email[:2] in ("u:", "s:"): usage[email[2:]] = usage.get(email[2:], 0) + int(st.get("value", 0))
        for item in xray_api("statsgetallonlineusers").get("users", []):
            email = item.split(">>>")[1]
            if email[:2] in ("u:", "s:"):  # 앱 접속("u:")은 중국 접속 확인에만 쓴다
                ips[email[2:] if email[0] == "s" else email] = list(xray_api("statsonlineiplist", "-email", email).get("ips", {}))
    except Exception:
        pass
    if os.environ.get("AWG_SECRET"):
        names = {awg_keys(r["uuid"])[1]: r["name"] for r in q("SELECT name, uuid FROM users")}
        active = set()
        for cmd, iface in ((AWG, "awg0"), (WG, "wg0")):
            try:
                out = subprocess.run([cmd, "show", iface, "transfer"], check=True, capture_output=True, text=True, timeout=10).stdout
            except Exception:
                continue
            for line in out.splitlines():
                key, rx, tx = line.split("\t")
                total, last = int(rx) + int(tx), wg_last.get((iface, key))
                wg_last[(iface, key)] = total
                if last is not None and key in names:  # 첫 관측은 기준점으로만 쓴다
                    usage[names[key]] = usage.get(names[key], 0) + (total - last if total >= last else total)
                    if total != last: active.add((cmd, iface, key))
        add_endpoints(active, names, ips)
    return usage, ips

def record(usage, ips):
    for name, n in usage.items():
        if n > 0: q("UPDATE users SET used=COALESCE(used,0)+? WHERE name=?", (int(n), name))
    now = time.time()
    for name, seen in ips.items():
        country.note(name.removeprefix("u:"), seen)
        if name.startswith("u:"): continue
        for ip in seen:
            link_ips.setdefault(name, {})[hashlib.sha256(salt + ip.encode()).hexdigest()] = now

def detect_sharing():
    """서로 다른 주소 3곳 이상에서 10분 넘게 동시에 쓰면 그 링크만 막는다."""
    now = time.time()
    for name in list(link_ips):
        seen = link_ips[name] = {k: t for k, t in link_ips[name].items() if now - t < SEEN_SECONDS}
        owner = q("SELECT * FROM users WHERE name=?", (name,))
        if len(seen) < (device_limit(owner[0]) + SHARE_IPS - 1 if owner else SHARE_IPS):
            link_since.pop(name, None)
            if not seen: del link_ips[name]
        elif now - link_since.setdefault(name, now) >= SHARE_SECONDS:
            q("UPDATE users SET blocked=1, strikes=COALESCE(strikes,0)+1 WHERE name=? AND blocked=0", (name,))
            q("INSERT INTO audit VALUES(?,?,?)", (int(now), "link-blocked", name))
            del link_ips[name], link_since[name]

def config_ok(path):
    if not os.path.exists(XRAY_BIN): return True
    return subprocess.run([XRAY_BIN, "run", "-test", "-c", path], capture_output=True).returncode == 0

def sync_xray():
    """허용된 계정만 Xray에 반영한다. 직접 만든 기존 접속 정보는 그대로 둔다."""
    with lock:
        try: sync_awg()
        except Exception as e: print("awg sync failed:", e)
        try: sync_wg()
        except Exception as e: print("wg sync failed:", e)
        cfg = json.load(open(XRAY))
        users = allowed()
        changed = False
        for ib in cfg["inbounds"]:
            proto = ib.get("protocol", "vless")
            if proto not in ("vless", "hysteria", "shadowsocks"): continue
            st = ib["settings"]
            new = [c for c in st["clients"] if c.get("email", "")[:2] not in ("u:", "s:")]
            for r in (u for u in users if u["device"]):
                if proto == "hysteria":
                    auth = {"auth": r["uuid"]}
                elif proto == "shadowsocks":
                    auth = {"password": ss_key(st["password"], r["uuid"])}
                elif ib.get("streamSettings", {}).get("network") == "xhttp":
                    auth = {"id": r["uuid"]}
                else:
                    auth = {"id": r["uuid"], "flow": "xtls-rprx-vision"}
                new.append({**auth, "email": "u:" + r["name"]})
            if proto == "hysteria":
                new += [{"auth": u["sub_uuid"], "email": "s:" + u["name"]} for u in users if u["sub_uuid"] and not u["blocked"]]
            if proto == "vless" and ib.get("tag") != "cdn":  # 구독 링크 (외부 앱)
                flow = {} if ib.get("streamSettings", {}).get("network") == "xhttp" else {"flow": "xtls-rprx-vision"}
                new += [{"id": u["sub_uuid"], **flow, "email": "s:" + u["name"]} for u in users if u["sub_uuid"] and not u["blocked"]]
            changed = changed or new != st["clients"]
            st["clients"] = new
        plain = json.dumps(cfg)
        changed = add_stats(cfg) or changed
        if not changed:
            return
        record(*collect())  # 다시 시작하면 집계가 0이 되므로 먼저 거둔다
        tmp = XRAY + ".new.json"
        with open(tmp, "w") as f: json.dump(cfg, f, indent=2)
        if not config_ok(tmp):  # 집계 설정을 못 읽는 Xray면 집계만 빼고 계속 서비스한다
            with open(tmp, "w") as f: f.write(plain)
        os.chmod(tmp, 0o644)
        os.replace(tmp, XRAY)
        subprocess.run(RELOAD.split(), check=True)

def server_info():
    inbounds = json.load(open(XRAY))["inbounds"]
    ib = inbounds[0]
    r = ib["streamSettings"]["realitySettings"]
    hy = next((i for i in inbounds if i.get("protocol") == "hysteria" and i.get("tag") != "hy2obfs"), None)
    extra = {"hysteria": {"port": hy["port"], "sni": os.environ["VPN_DOMAIN"]}} if hy and os.environ.get("VPN_DOMAIN") else {}
    ob = inbound(inbounds, "hy2obfs")
    if ob and os.environ.get("VPN_DOMAIN"):
        extra["hyobfs"] = {"port": ob["port"], "sni": os.environ["VPN_DOMAIN"], "password": ob["streamSettings"]["finalmask"]["udp"][0]["settings"]["password"]}
    if os.path.exists(os.environ.get("HOP_MARK", "/etc/vpn-hop")):
        for key, ports in (("hysteria", "20000-20100"), ("hyobfs", "20101-20200")):
            if key in extra: extra[key]["hop"] = ports
    cdn = inbound(inbounds, "cdn")
    if cdn:
        st = cdn["streamSettings"]
        extra["cdn"] = {"host": st["tlsSettings"]["serverName"], "port": cdn["port"], "path": st["xhttpSettings"]["path"]}
    xh, ss = inbound(inbounds, "xhttp"), inbound(inbounds, "ss")
    if xh: extra["xhttp"] = {"port": xh["port"], "path": xh["streamSettings"]["xhttpSettings"]["path"]}
    if ss: extra["ss"] = {"port": ss["port"], "method": ss["settings"]["method"], "password": ss["settings"]["password"]}
    return {**extra, "address": os.environ["VPN_ADDRESS"], "port": ib["port"], "flow": "xtls-rprx-vision",
            "security": "reality", "sni": r["serverNames"][0], "publicKey": os.environ["VPN_PUBLIC_KEY"],
            "shortId": r["shortIds"][0], "fingerprint": "chrome", "name": "Tokyo, Japan"}

NODES = os.environ.get("VPN_NODES", "/etc/vpn-nodes.json")

def nodes():
    try:
        with open(NODES) as f: return json.load(f)
    except FileNotFoundError:
        return []

def node_list(user_uuid):
    """앱에 주는 추가 서버 목록. 서버마다 Shadowsocks 키가 다르다."""
    out = []
    for n in nodes():
        item = {k: v for k, v in n.items() if k != "tokenHash"}
        if "ss" in item: item["ssUser"] = ss_key(item["ss"]["password"], user_uuid)
        out.append(item)
    return out

# ---------- 추가 서버 ----------
@app.get("/api/node")
def node_users(req: Request):
    t = sha(req.headers.get("authorization", "").removeprefix("Bearer "))
    if not any(hmac.compare_digest(t, n.get("tokenHash", "")) for n in nodes()):
        raise HTTPException(401)
    users = allowed()
    rows = [u for u in users if has_peer(u)]
    awg = bool(os.environ.get("AWG_SECRET"))
    subs = [{"name": u["name"], "uuid": u["sub_uuid"]} for u in users if u["sub_uuid"] and not u["blocked"]]
    return {"subs": subs, "users": [{"name": r["name"], "uuid": r["uuid"], **({"awgKey": awg_keys(r["uuid"])[1], "awgIp": awg_ip(r["id"]), "wgIp": wg_ip(r["id"])} if awg else {})} for r in rows]}

class Usage(BaseModel):
    usage: dict[str, int] = {}
    ips: dict[str, list[str]] = {}

@app.post("/api/node/usage")
def node_usage(b: Usage, req: Request):
    t = sha(req.headers.get("authorization", "").removeprefix("Bearer "))
    if not any(hmac.compare_digest(t, n.get("tokenHash", "")) for n in nodes()):
        raise HTTPException(401)
    record(b.usage, b.ips)
    return {"ok": True}

# ---------- 구독 링크 ----------
SUB_URL = os.environ.get("SUB_URL", "https://bluepine-note.duckdns.org:8443")

def vless_links(user_uuid):
    out = []
    for s in [server_info()] + nodes():  # 속도 우선(Hysteria2)을 맨 위에 둔다
        h = s.get("hysteria")
        if h:
            pin = f"&pinSHA256={h['pin']}" if h.get("pin") else ""
            out.append(f"hysteria2://{user_uuid}@{s['address']}:{h['port']}/?sni={h['sni']}{pin}#" + urllib.parse.quote(f"Bluepine {s['name']} 속도 우선"))
    for s in [server_info()] + nodes():
        common = f"encryption=none&security=reality&sni={s['sni']}&fp=chrome&pbk={s['publicKey']}&sid={s['shortId']}"
        label = urllib.parse.quote("Bluepine " + s["name"])
        out.append(f"vless://{user_uuid}@{s['address']}:{s['port']}?{common}&type=tcp&flow=xtls-rprx-vision#{label}")
        if "xhttp" in s:
            path = urllib.parse.quote(s["xhttp"]["path"], safe="")
            out.append(f"vless://{user_uuid}@{s['address']}:{s['xhttp']['port']}?{common}&type=xhttp&path={path}#{label}%20XHTTP")
    return out

@app.get("/sub/{token}")
def subscription(token: str):
    rows = q("SELECT * FROM users WHERE sub=?", (token,))
    if not rows: raise HTTPException(404)
    u = rows[0]; usable(u)
    if u["blocked"]: raise HTTPException(403, "Link blocked. Reissue it on My account.")
    body = base64.b64encode("\n".join(vless_links(u["sub_uuid"])).encode()).decode()
    return PlainTextResponse(body, headers={"Cache-Control": "no-store", "profile-title": "Bluepine",
        "subscription-userinfo": f"upload=0; download={u['used'] or 0}; total={quota_gb(u) * GB}; expire={u['expires']}"})

# ---------- 앱 API ----------
def awg_confs(u):
    """(서버 이름, AmneziaWG 설정 파일) 목록. 구독 링크를 만든 계정이 쓴다."""
    info = awg_info(u["name"])
    if not info: return []
    servers = [(server_info()["name"], info)] + [(n["name"], n["awg"]) for n in nodes() if "awg" in n]
    out = []
    for name, a in servers:
        params = "".join(f"{k} = {v}\n" for k, v in a["params"].items())
        out.append((name, f"[Interface]\nPrivateKey = {info['privateKey']}\nAddress = {info['address']}\nDNS = 94.140.14.14, 94.140.15.15\nMTU = 1280\n{params}\n[Peer]\nPublicKey = {a['serverKey']}\nAllowedIPs = 0.0.0.0/0\nEndpoint = {a['endpoint']}\nPersistentKeepalive = 25\n"))
    return out

AWG_VARIANTS = (None, (1200, 8), (1120, 3))  # (MTU, Jc). 첫 번째는 서버가 준 값 그대로

@app.get("/sub/{token}/awg/{i}")
def sub_awg(token: str, i: int, v: int = 0):
    rows = q("SELECT * FROM users WHERE sub=?", (token,))
    if not rows: raise HTTPException(404)
    u = rows[0]; usable(u)
    if u["blocked"]: raise HTTPException(403, "Link blocked. Reissue it on My account.")
    confs = awg_confs(u)
    if not 0 <= i < len(confs): raise HTTPException(404)
    if not 0 <= v < len(AWG_VARIANTS): raise HTTPException(404)
    text = confs[i][1]
    if AWG_VARIANTS[v]:  # 안 붙는 망용. MTU와 Jc는 서버와 달라도 연결된다 (앱의 자동 조정과 같은 값)
        mtu, jc = AWG_VARIANTS[v]
        text = re.sub(r"(?m)^MTU = .*$", f"MTU = {mtu}", text)
        text = re.sub(r"(?m)^Jc = .*$", f"Jc = {jc}", text)
    return PlainTextResponse(text, headers={"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="bluepine-{i + 1}{"-" + str(v + 1) if v else ""}.conf"'})

class Login(BaseModel):
    username: str = Field(max_length=32)
    password: str = Field(max_length=128)
    device_id: str = Field(min_length=8, max_length=128)
    device_name: str = Field("", max_length=60)

def usable(u):
    if not u["active"]: raise HTTPException(403, "Account suspended.")
    if u["expires"] <= time.time(): raise HTTPException(403, "Subscription expired.")
    if over(u): raise HTTPException(403, "Data used up.")

@app.post("/api/login")
def login(b: Login, req: Request):
    key = (req.client.host, b.username)
    throttle(key)
    rows = q("SELECT * FROM users WHERE name=?", (b.username,))
    try:
        ph.verify(rows[0]["pw"] if rows else DUMMY, b.password)
        if not rows: raise ValueError
    except Exception:
        fails[key].append(time.time())
        raise HTTPException(401, "Wrong ID or password.")
    u = rows[0]; usable(u)
    if u["linkonly"]: raise HTTPException(403, "Link-only plan. Use your subscription link.")
    dev = sha(b.device_id)
    if u["trial"]:
        used = q("SELECT name FROM trials WHERE device=?", (dev,))
        if used and used[0]["name"] != u["name"]:
            raise HTTPException(403, "This device already used a free trial.")
        q("INSERT OR IGNORE INTO trials VALUES(?,?)", (dev, u["name"]))
    token = secrets.token_urlsafe(32)
    # 기기 수를 넘으면 가장 오래전에 로그인한 기기부터 자동 로그아웃한다.
    q("DELETE FROM devices WHERE name=? AND device=?", (u["name"], dev))
    others = q("SELECT device FROM devices WHERE name=? ORDER BY last DESC, rowid DESC", (u["name"],))
    limit = device_limit(u)
    for old in others[limit - 1:]:
        q("DELETE FROM devices WHERE name=? AND device=?", (u["name"], old["device"]))
    # 1대 계정은 접속 키(uuid)도 바꿔 이전 기기를 확실히 끊는다. 여러 대 계정은 남는 기기가 키를 같이 써서 유지한다.
    if limit == 1 and others:
        q("UPDATE users SET uuid=? WHERE name=?", (str(uuid.uuid4()), u["name"]))
        u = q("SELECT * FROM users WHERE name=?", (u["name"],))[0]
    q("INSERT INTO devices(name,device,token,last,label) VALUES(?,?,?,?,?)", (u["name"], dev, sha(token), int(time.time()), b.device_name.strip()))
    q("UPDATE users SET device=?, last=? WHERE name=?", (dev, int(time.time()), u["name"]))
    sync_xray()
    return {"token": token, "expires": u["expires"], "uuid": u["uuid"], "server": server_info(), "awg": awg_info(u["name"]), "wg": wg_info(u["name"]), "ssUser": ss_user(u["name"]), "nodes": node_list(u["uuid"])}

@app.get("/api/status")
def status(req: Request):
    t = req.headers.get("authorization", "").removeprefix("Bearer ")
    rows = q("SELECT users.* FROM users JOIN devices ON devices.name=users.name WHERE devices.token=?", (sha(t),))
    if not rows: raise HTTPException(401, "다시 로그인하세요.")
    usable(rows[0])
    q("UPDATE devices SET last=? WHERE token=?", (int(time.time()), sha(t)))
    return {"expires": rows[0]["expires"], "server": server_info(), "ssUser": ss_user(rows[0]["name"]), "nodes": node_list(rows[0]["uuid"])}

# ---------- 관리자 ----------
def session(req):
    rows = q("SELECT * FROM sessions WHERE sid=? AND expires>?", (sha(req.cookies.get("sid", "")), int(time.time())))
    return rows[0] if rows else None

def page(body):
    r = HTMLResponse(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>VPN 관리자</title><style>body{{font:16px sans-serif;max-width:640px;margin:auto;padding:16px}}
input,button,select{{font:inherit;padding:8px;margin:4px 0}}.u{{border:1px solid #ccc;border-radius:8px;padding:12px;margin:10px 0}}
form{{display:inline}}</style>{body}""")
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Frame-Options"] = "DENY"
    return r

# ---- 계좌이체 결제: 화면 캡처를 받고, 관리자가 통장을 확인한 뒤 승인한다 ----
PLANS = {1: ("1개월", 30), 6: ("6개월", 180), 12: ("1년", 365)}  # 개월: (이름, 일)
PRICES = {50: {1: 4000, 6: 17500, 12: 30000}, 200: {1: 8000, 6: 35000, 12: 60000}, 500: {1: 14000, 6: 61000, 12: 105000}}  # 월 GB: {개월: 원}
ADDON = {1: 3000, 6: 16000, 12: 30000}  # 기기 1대 추가 가격 (개월: 원)
MAX_ADDON = 4
# 코인(USDT) 결제는 달러 값으로 받는다.
USD = {50: {1: 3, 6: 12, 12: 21}, 200: {1: 6, 6: 25, 12: 42}, 500: {1: 10, 6: 43, 12: 72}}
ADDON_USD = {1: 2, 6: 11, 12: 21}
COIN_TAG = "USDT · "  # USDT(TRC20). 금액은 달러 가격과 같다
# 중국어 화면: 원화에 1,000원을 더해 팔고 위안은 참고로 보여준다 (2026-12 환율 약 200원)
ZH_EXTRA, ZH_EXTRA_USD, KRW_PER_CNY = 1000, 0.7, 200

def yuan(won): return f"¥{won / KRW_PER_CNY:g}"

def usd_price(months, addon, quota, extra=0, link=0):
    if link: return round(link_price(months, quota, link) / 1400 + (ZH_EXTRA_USD if extra else 0), 1)
    usd = ADDON_USD[months] * addon if addon else USD[quota][months]
    return round(usd + ZH_EXTRA_USD, 2) if extra else usd
MAX_IMAGE = 5_000_000
AI_MARKS = [b"c2pa", b"trainedAlgorithmicMedia", b"Midjourney", b"DALL-E", b"Stable Diffusion", b"ChatGPT", b"OpenAI", b"Gemini", b"Firefly", b"sd-metadata", b"parameters\x00"]
EDIT_MARKS = [b"Photoshop", b"GIMP", b"PicsArt", b"Snapseed", b"Canva", b"Lightroom"]

def receipts(): return os.path.join(os.path.dirname(DB), "receipts")

def setting(key):
    r = q("SELECT value FROM settings WHERE key=?", (key,))
    return r[0]["value"] if r else ""

def suspicious(data):
    """파일에 남은 흔적만 본다. 흔적이 없어도 가짜일 수 있으므로 참고용이다."""
    low = data.lower(); out = []
    if any(m.lower() in low for m in AI_MARKS): out.append("AI 생성 흔적")
    if any(m.lower() in low for m in EDIT_MARKS): out.append("편집 프로그램 흔적")
    return ", ".join(out)

# 구독 링크 전용: 앱이 없는 대신 싸고, 용량(10~1000GB)과 기기 수(1~5)를 고른다
LINK_BASE, LINK_PER_GB, LINK_MAX_GB, LINK_MAX_DEVICES = 2000, 20, 1000, 5
LINK_FACTOR, LINK_DEVICE = {1: 1, 6: 4.5, 12: 7.5}, {1: 2000, 6: 11000, 12: 20000}

def link_price(months, gb, devices):
    return int((LINK_BASE + LINK_PER_GB * gb) * LINK_FACTOR[months]) + LINK_DEVICE[months] * (devices - 1)

def product(months, addon, quota=200, extra=0, link=0):
    name = PLANS[months][0]
    if link: return f"구독 링크 전용 {name} (월 {quota}GB · 기기 {link}대)", link_price(months, quota, link) + extra
    return (f"기기 {addon}대 추가 {name}", ADDON[months] * addon + extra) if addon else (f"{name} 이용권 (월 {quota}GB)", PRICES[quota][months] + extra)

# 이용권 코드: 한국에서 미리 사 두고 내 계정에 입력한다. 서버에는 해시만 남긴다.
CODE_TAG = "CODE · "
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

def code_hash(code): return sha(re.sub(r"[^A-Z0-9]", "", code.upper()))

def redeem(req, name, code):
    """성공하면 None, 아니면 이유."""
    key = (req.headers.get("x-client-ip") or req.client.host, "code:" + name)
    throttle(key)
    h = code_hash(code)
    rows = q("SELECT * FROM codes WHERE hash=? AND used_by IS NULL", (h,))
    if not rows:
        fails.setdefault(key, []).append(time.time())
        return "없거나 이미 쓴 코드예요."
    c, u = rows[0], q("SELECT * FROM users WHERE name=?", (name,))[0]
    if not u["active"]: return "정지된 계정이에요."
    if not u["trial"] and u["expires"] > time.time() and bool(u["linkonly"]) != bool(c["link"]): return "지금 이용권이 끝난 뒤에 종류를 바꿀 수 있어요."
    # 두 번 쓰지 못하게 먼저 차지한다
    if not q("UPDATE codes SET used_by=?, used_at=? WHERE hash=? AND used_by IS NULL RETURNING hash", (name, int(time.time()), h)): return "없거나 이미 쓴 코드예요."
    q("INSERT INTO payments(name,depositor,at,hash,months,addon,quota,link,status) VALUES(?,?,?,?,?,0,?,?,'approve')", (name, CODE_TAG + h[:8], int(time.time()), "code:" + h, c["months"], c["quota"], c["link"]))
    grant(q("SELECT * FROM payments WHERE hash=?", ("code:" + h,))[0])
    q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), "code-redeem", name))

def code_admin(tok):
    plans = "".join(f"<option value={g}:{m}>{g}GB {PLANS[m][0]} ({PRICES[g][m]:,}원)" for g in PRICES for m in PLANS)
    out = f"""<h3>이용권 코드</h3><form method=post action=/admin/code>{tok}<select name=plan><optgroup label='앱 포함'>{plans}</optgroup><option value=link>구독 링크 전용 (아래 값)</select><br>
링크 전용: <input name=gb type=number min=10 max={LINK_MAX_GB} value=100>GB <input name=devices type=number min=1 max={LINK_MAX_DEVICES} value=1>대 <select name=months>{"".join(f"<option value={m}>{PLANS[m][0]}" for m in PLANS)}</select> <button name=action value=make>코드 만들기</button></form>"""
    for c in q("SELECT rowid AS id, * FROM codes WHERE used_by IS NULL ORDER BY created DESC"):
        name, won = product(c["months"], 0, c["quota"], 0, c["link"])
        out += f"<div class=u>미사용 · {name} · {won:,}원 · {time.strftime('%m-%d %H:%M', time.gmtime(c['created'] + 32400))} <form method=post action=/admin/code>{tok}<input type=hidden name=cid value={c['id']}><button name=action value=cancel>취소</button></form></div>"
    return out

def refund_amount(p):
    """결제 후 7일 이내는 전액, 그 뒤에는 안 쓴 날만큼."""
    won, days, now = product(p["months"], p["addon"], p["quota"], p["extra"], p["link"])[1], PLANS[p["months"]][1], int(time.time())
    if now - p["at"] <= 7 * 86400: return won
    used = min(days, max(0, -(-(now - (p["start"] or p["at"])) // 86400)))
    return won * (days - used) // days

def pay_page(notice="", status=200, who="", addon=0, zh=False, nobank=False, link=False):
    extra = ZH_EXTRA if zh else 0
    def price(won): return yuan(won + extra) if zh else f"{won:,}원"
    account, coin = setting("payinfo"), setting("usdt")
    if zh or nobank: account = ""  # 중국인에게는 국내 계좌를 보여주지 않는다
    if addon:
        plans = "".join(f"<option value=200:{m} data-krw={ADDON[m] * addon + extra} data-usd={usd_price(m, addon, 200, extra)}>{n} " + (f"({price(ADDON[m] * addon)})" if zh else f"(1대당 {ADDON[m]:,}원)") for m, (n, _) in PLANS.items())
    else:
        plans = "".join(f"<option value={g}:{m} data-krw={won + extra} data-usd={usd_price(m, 0, g, extra)}{' selected' if (g, m) == (200, 1) else ''}>월 {g}GB · {PLANS[m][0]} {price(won)}" for g, p in PRICES.items() for m, won in p.items())
    if link:
        plans = "".join(f"<option value=link:{m} data-f={LINK_FACTOR[m]} data-d={LINK_DEVICE[m]}>{n}" for m, (n, _) in PLANS.items())
    kinds = "".join(f"<option value={i}{' selected' if i == addon else ''}>" + (f"기기 {i}대 추가" if i else "이용권 (기기 1대)") for i in range(MAX_ADDON + 1))
    number = max(re.findall(r"[0-9][0-9-]{6,}", account), key=len, default="")
    copy = lambda value, label: f"<button type=button data-copy='{html.escape(value)}' onclick=\"var t=this;navigator.clipboard.writeText(t.dataset.copy).then(function(){{t.textContent='✓'}})\">{label}</button>"
    bank = f"<p id=bank>받는 계좌<br><b>{html.escape(account)}</b>{copy(number, '계좌번호 복사') if number else ''}</p>" if account else ""
    ways = ([("bank", "계좌이체")] if account else []) + ([("usdt", "코인 USDT (TRC20)")] if coin else [])
    methods = "".join(f"<label class=way><input type=radio name=method value={v}{' checked' if not i else ''}> {t}</label>" for i, (v, t) in enumerate(ways))
    cc = f"""<div id=cc><p>USDT (TRC20) 받는 주소<br><b style=word-break:break-all>{coin}</b>{copy(coin, "코인 주소 복사")}</p><small>TRC20 네트워크로만 보내 주세요. 다른 네트워크로 보내면 돌려받을 수 없어요. 아래에 거래 번호(TXID)를 적고 완료 화면을 올려 주세요.</small></div>""" if coin else ""
    script = f"""<script>var pl=document.getElementById("plan"),ways=document.querySelectorAll("input[name=method]");function pick(){{var c=document.querySelector("input[name=method]:checked").value=="usdt",o=pl.options[pl.selectedIndex],u=o.dataset.usd,w=+o.dataset.krw;var g=document.getElementById("gb");if(g){{var gb=Math.min({LINK_MAX_GB},Math.max(10,Math.floor(+g.value)||10));w=Math.floor(({LINK_BASE}+{LINK_PER_GB}*gb)*o.dataset.f)+o.dataset.d*(document.getElementById("devices").value-1);u=Math.round((w/1400+{ZH_EXTRA_USD if zh else 0})*10)/10;w+={extra}}}document.getElementById("total").textContent=c?u+" USDT":{"'¥'+w/" + str(KRW_PER_CNY) if zh else "w.toLocaleString('en-US')+'원'"}}}ways.forEach(function(r){{r.onchange=pick}});pl.onchange=pick;var a=document.getElementById("gb");if(a){{a.oninput=pick;document.getElementById("devices").onchange=pick}}pick()</script>"""
    switch = "<p><a href=/pay>앱 포함 이용권 보기</a></p>" if link else "<p><a href='/pay?link=1'>앱 없이 더 싸게: 구독 링크 전용</a></p>"
    if link:
        pick = f"""<p>구독 링크 전용 (Bluepine 앱은 쓸 수 없어요)</p><select name=plan id=plan>{plans}</select><input name=gb id=gb type=number min=10 max={LINK_MAX_GB} step=1 value=100 required aria-label=GB><small>월 데이터 (GB, 10~{LINK_MAX_GB}, 1GB 단위)</small><select name=devices id=devices>{"".join(f"<option value={i}>기기 {i}대" for i in range(1, LINK_MAX_DEVICES + 1))}</select>"""
    else:
        pick = f"""<select name=addon onchange="location='/pay?addon='+this.value">{kinds}</select><select name=plan id=plan>{plans}</select>"""
    form = f"""{bank}{cc}{switch}<form method=post action=/pay enctype=multipart/form-data>{pick}<p>결제 금액<br><b id=total style=font-size:28px></b></p>{methods}<input name=name placeholder="Bluepine ID" value="{html.escape(who)}" required maxlength=32>
<input name=password type=password placeholder="비밀번호" required maxlength=128><input name=depositor placeholder="입금자 이름 (코인은 TXID)" required maxlength=64>
<p>이체 완료 화면 캡처 (PNG/JPG, 5MB까지)</p><input name=shot type=file accept="image/png,image/jpeg" required><button>보내기</button></form>
<small>관리자가 입금을 확인하면 이용 기간이 늘어나요. 캡처는 확인 후 삭제해요. 계좌번호는 가리고 올려도 돼요.</small>{script}""" if account or coin else "<p>결제는 준비 중이에요.</p>"
    return HTMLResponse(f"""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Bluepine 이용권</title>
<style>body{{background:#F5F8FF;color:#16213A;font:16px/1.7 system-ui,sans-serif;max-width:440px;margin:0 auto;padding:30px 20px;text-align:center;word-break:keep-all}}
input,button,select{{box-sizing:border-box;width:100%;margin-top:10px;padding:13px;border-radius:13px;border:1px solid #DCE3F0;background:#fff;color:#16213A;font:inherit}}
button{{background:#2F6BFF;color:#fff;border:0;font-weight:700}}.way{{display:block;margin-top:10px;padding:13px;border-radius:13px;border:2px solid #DCE3F0;background:#fff;font-weight:700}}.way input{{width:auto;margin:0 6px 0 0}}.way:has(:checked){{border-color:#2F6BFF}}a{{color:#2F6BFF}}small,p{{color:#6B7890}}p b{{color:#16213A;font-size:19px}}</style>
<h2>🌲 Bluepine 이용권</h2>{notice}{form}<p><a href=/me>내 계정</a> · <a href=/get>처음으로</a></p></html>""", status)

def zh_account(name):
    return bool(q("SELECT 1 FROM users WHERE name=? AND zh=1", (name,)))

@app.get("/pay")
def pay_get(req: Request, addon: int = 0, link: int = 0):
    s = web_session(req)
    who = s["name"] if s else ""
    return pay_page(who=who, addon=max(0, min(addon, MAX_ADDON)), zh=req.cookies.get("lang") == "zh", nobank=zh_account(who), link=bool(link))

@app.post("/pay")
def pay(req: Request, name: str = Form("", max_length=32), password: str = Form("", max_length=128), depositor: str = Form("", max_length=64), months: int = Form(1), addon: int = Form(0), plan: str = Form("", max_length=12), quota: int = Form(200), method: str = Form("bank", max_length=8), gb: int = Form(100), devices: int = Form(1), shot: UploadFile = File(...)):
    zh = req.cookies.get("lang") == "zh"
    link = plan.startswith("link:")
    def fail(text): return pay_page(f"<p style=color:#FF8A8A>{text}</p>", 400, zh=zh, nobank=zh_account(name), link=link)
    if method not in ("bank", "usdt") or (method == "bank" and (zh or zh_account(name))) or not setting("usdt" if method == "usdt" else "payinfo"): return fail("결제는 준비 중이에요.")
    if method == "usdt":
        depositor = depositor.strip().lower()
        if not re.fullmatch("[0-9a-f]{64}", depositor): return fail("거래 번호(TXID) 64자리를 적어 주세요.")
        if q("SELECT 1 FROM payments WHERE depositor=? AND status<>'reject'", (COIN_TAG + depositor,)): return fail("이미 사용한 거래 번호예요.")
    elif len(depositor) > 30: return fail("입금자 이름이 너무 길어요.")
    key = (req.headers.get("x-client-ip") or req.client.host, name)
    throttle(key)
    rows = q("SELECT * FROM users WHERE name=?", (name,))
    try:
        ph.verify(rows[0]["pw"] if rows else DUMMY, password)
        if not rows: raise ValueError
    except Exception:
        fails.setdefault(key, []).append(time.time())
        return fail("아이디 또는 비밀번호가 틀렸어요.")
    if link:
        try: months = int(plan[5:])
        except ValueError: return fail("이용권을 골라 주세요.")
        quota, addon = gb, 0
        if months not in PLANS or not 10 <= gb <= LINK_MAX_GB or not 1 <= devices <= LINK_MAX_DEVICES: return fail("이용권을 골라 주세요.")
    elif plan:
        try: quota, months = map(int, plan.split(":"))
        except ValueError: return fail("이용권을 골라 주세요.")
    if months not in PLANS or (not link and quota not in PRICES) or not 0 <= addon <= MAX_ADDON: return fail("이용권을 골라 주세요.")
    paid = not rows[0]["trial"] and rows[0]["expires"] > time.time()
    if paid and bool(rows[0]["linkonly"]) != link: return fail("지금 이용권이 끝난 뒤에 종류를 바꿀 수 있어요.")
    if addon and rows[0]["linkonly"]: return fail("구독 링크 전용은 결제할 때 기기 수를 골라요.")
    if addon and (rows[0]["trial"] or rows[0]["expires"] <= time.time()): return fail("기기 추가는 유료 이용권을 쓰는 중에만 살 수 있어요.")
    if not depositor.strip(): return fail("입금자 이름을 적어 주세요.")
    if q("SELECT 1 FROM payments WHERE name=? AND status='pending'", (name,)): return fail("이미 확인을 기다리는 결제가 있어요.")
    if q("SELECT count(*) AS n FROM payments WHERE status='pending'")[0]["n"] >= 100: return fail("접수가 밀려 있어요. 잠시 후 다시 해 주세요.")
    data = shot.file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE: return fail("파일이 너무 커요. 5MB까지예요.")
    if not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")): return fail("PNG나 JPG 화면 캡처만 올릴 수 있어요.")
    digest = hashlib.sha256(data).hexdigest()
    try:
        q("INSERT INTO payments(name,depositor,at,hash,warn,months,addon,quota,link) VALUES(?,?,?,?,?,?,?,?,?)", (name, (COIN_TAG if method == "usdt" else "") + depositor.strip(), int(time.time()), digest, suspicious(data), months, addon, quota, devices if link else 0))
    except sqlite3.IntegrityError:
        return fail("이미 사용한 캡처예요.")
    os.makedirs(receipts(), mode=0o700, exist_ok=True)
    with open(os.path.join(receipts(), digest), "wb") as f: f.write(data)
    if zh: q("UPDATE payments SET extra=? WHERE hash=?", (ZH_EXTRA, digest))
    return pay_page("<p style=color:#5CE0A0>접수했어요! 입금을 확인한 뒤 기간을 늘려 드려요.</p>", zh=zh, nobank=zh_account(name), link=link)

@app.get("/admin/receipt/{pid}")
def receipt(pid: int, req: Request):
    if not session(req): raise HTTPException(403)
    r = q("SELECT hash FROM payments WHERE id=? AND status='pending'", (pid,))
    if not r: raise HTTPException(404)
    path = os.path.join(receipts(), r[0]["hash"])
    with open(path, "rb") as f: png = f.read(4) == b"\x89PNG"
    return FileResponse(path, media_type="image/png" if png else "image/jpeg", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

def grant(p):
    """승인한 결제(또는 이용권 코드)의 기간·용량·기기 수를 계정에 적용한다."""
    pid = p["id"]
    now = int(time.time())
    start = now if p["addon"] else max(now, q("SELECT expires FROM users WHERE name=?", (p["name"],))[0]["expires"])
    q("UPDATE payments SET start=? WHERE id=?", (start, pid))
    if p["addon"]:
        q("INSERT INTO addons VALUES(?,?,?)", (p["name"], p["addon"], int(time.time()) + PLANS[p["months"]][1] * 86400))
    else:
        u = q("SELECT * FROM users WHERE name=?", (p["name"],))[0]
        days = PLANS[p["months"]][1] * 86400
        # 체험·만료·데이터 소진 상태면 지금부터 새로 시작한다. 더 큰 한도는 산 기간만큼 바로 적용한다.
        fresh = u["trial"] or u["expires"] <= now or over(u)
        begin = now if fresh or p["quota"] > quota_gb(u) else start
        if fresh: q("UPDATE users SET used=0, period=? WHERE name=?", (now, p["name"]))
        q("INSERT INTO quotas VALUES(?,?,?,?,?)", (p["name"], begin, begin + days, p["quota"], pid))
        q("UPDATE users SET expires=max(expires,?)+?, trial=0 WHERE name=?", (int(time.time()), PLANS[p["months"]][1] * 86400, p["name"]))
        if p["link"]:  # 앱 로그인은 지우고 산 기기 수를 적용한다
            q("UPDATE users SET linkonly=1, max_devices=?, device=NULL, token=NULL, uuid=? WHERE name=?", (p["link"], str(uuid.uuid4()), p["name"]))
            q("DELETE FROM devices WHERE name=?", (p["name"],))
        elif u["linkonly"]:
            q("UPDATE users SET linkonly=0, max_devices=1 WHERE name=?", (p["name"],))

@app.post("/admin/payment")
def payment(req: Request, csrf: str = Form(...), pid: int = Form(...), action: str = Form(...)):
    s = checked(req, csrf)
    refund = q("SELECT * FROM payments WHERE id=? AND status='refund_req'", (pid,))
    if refund and action in ("refunded", "deny"):
        p = refund[0]
        if action == "refunded":
            days = PLANS[p["months"]][1] * 86400
            if p["addon"]:
                q("DELETE FROM addons WHERE rowid=(SELECT rowid FROM addons WHERE name=? AND count=? ORDER BY until DESC LIMIT 1)", (p["name"], p["addon"]))
            else:
                q("UPDATE users SET expires=max(?, expires-?) WHERE name=?", (int(time.time()), days, p["name"]))
                q("DELETE FROM quotas WHERE pid=?", (p["id"],))
        q("UPDATE payments SET status=? WHERE id=?", ("refunded" if action == "refunded" else "approve", pid))
        q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), "payment-" + action, p["name"]))
        for u in q("SELECT * FROM users WHERE name=?", (p["name"],)): enforce_limit(u)
        sync_xray()
        return dashboard(s, "<p>처리했습니다.</p>")
    r = q("SELECT * FROM payments WHERE id=? AND status='pending'", (pid,))
    if not r or action not in ("approve", "reject"): return dashboard(s, "<p>이미 처리한 결제입니다.</p>")
    p = r[0]
    if action == "approve":
        if not q("SELECT 1 FROM users WHERE name=?", (p["name"],)): return dashboard(s, "<p>삭제된 계정입니다.</p>")
        grant(p)
    q("UPDATE payments SET status=? WHERE id=?", (action, pid))
    q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), "payment-" + action, p["name"]))
    try: os.remove(os.path.join(receipts(), p["hash"]))
    except OSError: pass
    if action == "approve": sync_xray()
    return dashboard(s, "<p>처리했습니다.</p>")

@app.post("/admin/code")
def admin_code(req: Request, csrf: str = Form(...), action: str = Form(...), plan: str = Form("", max_length=12), gb: int = Form(100), devices: int = Form(1), months: int = Form(1), cid: int = Form(0)):
    s = checked(req, csrf)
    if action == "cancel":
        q("DELETE FROM codes WHERE rowid=? AND used_by IS NULL", (cid,))
        return dashboard(s, "<p>코드를 취소했어요.</p>")
    link = 0
    if plan == "link":
        if months not in PLANS or not 10 <= gb <= LINK_MAX_GB or not 1 <= devices <= LINK_MAX_DEVICES: return dashboard(s, "<p>값을 확인해 주세요.</p>")
        link = devices
    else:
        try: gb, months = map(int, plan.split(":"))
        except ValueError: return dashboard(s, "<p>이용권을 골라 주세요.</p>")
        if gb not in PRICES or months not in PLANS: return dashboard(s, "<p>이용권을 골라 주세요.</p>")
    code = "-".join("".join(secrets.choice(CODE_CHARS) for _ in range(4)) for _ in range(3))
    q("INSERT INTO codes(hash,months,quota,link,created) VALUES(?,?,?,?,?)", (code_hash(code), months, gb, link, int(time.time())))
    q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), "code-make", ""))
    return dashboard(s, f"<p style='font-size:22px'>새 코드: <b>{code}</b></p><p>{product(months, 0, gb, 0, link)[0]} · 지금만 보여요. 복사해서 손님에게 주세요.</p>")

@app.post("/admin/payinfo")
def payinfo(req: Request, csrf: str = Form(...), payinfo: str = Form("", max_length=100), usdt: str = Form("", max_length=60)):
    s = checked(req, csrf)
    usdt = usdt.strip()
    if usdt and not re.fullmatch("T[1-9A-HJ-NP-Za-km-z]{33}", usdt): return dashboard(s, "<p>USDT(TRC20) 주소는 T로 시작하는 34자리예요.</p>")
    q("INSERT OR REPLACE INTO settings VALUES('usdt',?)", (usdt,))
    q("INSERT OR REPLACE INTO settings VALUES('payinfo',?)", (payinfo.strip(),))
    return dashboard(s, "<p>받는 계좌 안내를 저장했습니다.</p>")

def admin_payments(tok):
    out = f"<h3>결제 확인</h3><form method=post action=/admin/payinfo>{tok}<input name=payinfo value='{html.escape(setting('payinfo'))}' placeholder='은행 · 계좌번호 · 예금주' maxlength=100> <input name=usdt value='{html.escape(setting('usdt'))}' placeholder='USDT(TRC20) 받는 주소' maxlength=60 size=36> <button>결제 안내 저장</button></form>"
    for p in q("SELECT * FROM payments WHERE status='pending' ORDER BY at"):
        warn = f"<br><b style=color:red>주의: {p['warn']}</b>" if p["warn"] else ""
        btn = "".join(f"<form method=post action=/admin/payment onsubmit=\"return confirm('{t}할까요?')\">{tok}<input type=hidden name=pid value={p['id']}><button name=action value={a}>{t}</button></form> " for a, t in [("approve", "승인"), ("reject", "거절")])
        out += f"<div class=u><b>{html.escape(p['name'])}</b> · 입금자 {html.escape(p['depositor'])} · {product(p['months'], p['addon'], p['quota'], p['extra'], p['link'])[0]} {product(p['months'], p['addon'], p['quota'], p['extra'], p['link'])[1]:,}원{f" · <b>{usd_price(p['months'], p['addon'], p['quota'], p['extra'], p['link'])} USDT 확인</b> (<a href=https://tronscan.org/#/transaction/{p['depositor'][len(COIN_TAG):]} target=_blank>거래 보기</a>)" if p['depositor'].startswith(COIN_TAG) else ''}<br>{time.strftime('%Y-%m-%d %H:%M', time.gmtime(p['at'] + 32400))} · <a href=/admin/receipt/{p['id']} target=_blank>캡처 보기</a>{warn}<br><b>통장에서 입금을 확인한 뒤 승인하세요.</b><br>{btn}</div>"
    for p in q("SELECT * FROM payments WHERE status='refund_req' ORDER BY at"):
        btn = "".join(f"<form method=post action=/admin/payment onsubmit=\"return confirm('{t}할까요?')\">{tok}<input type=hidden name=pid value={p['id']}><button name=action value={a}>{t}</button></form> " for a, t in [("refunded", "환불 완료"), ("deny", "환불 거절")])
        out += f"<div class=u><b>환불 신청</b> · {html.escape(p['name'])} · 입금자 {html.escape(p['depositor'])} · {product(p['months'], p['addon'], p['quota'], p['extra'], p['link'])[0]}<br>돌려줄 금액(오늘 기준) <b>{refund_amount(p):,}원</b><br>연락처: {html.escape(p['contact'] or '')}<br>돈을 보낸 뒤 '환불 완료'를 누르세요.<br>{btn}</div>"
    return out

@app.get("/admin")
def admin(req: Request, msg: str = ""):
    s = session(req)
    if not s:
        return page("""<h2>관리자 로그인</h2><form method=post action=/admin/login>
<input name=password type=password placeholder=비밀번호 required><br><button>로그인</button></form>""")
    return dashboard(s)

def quota_options(current):
    """관리자가 고르는 월 데이터양. 0은 무제한, auto는 산 요금제대로."""
    choices = [("auto", "요금제대로")] + [(str(g), f"{g}GB") for g in (10, 20, 50, 100, 200, 500, 1000)] + [("0", "무제한")]
    now = "auto" if current is None else str(current)
    if now not in dict(choices): choices.insert(1, (now, f"{now}GB"))
    return "".join(f"<option value={v}{' selected' if v == now else ''}>{t}" for v, t in choices)

def country_lines():
    if not os.path.exists(country.GEOIP): return "<p>접속 나라: 나라 파일이 없어요 (setup-nodes.sh를 다시 실행해 주세요)</p>"
    web = " · ".join(f"{n} {c}명" for n, c in country.summary(country.visits)) or "없음"
    if time.time() - country.unknown < country.KEEP: web += " <span style=color:red>(중계 서버가 방문자 주소를 안 넘겨요)</span>"
    vpn = " · ".join(f"{n} {c}개" for n, c in country.summary()) or "없음"
    return f"<p>최근 1시간 <b>사이트 방문</b> 나라: <b>{web}</b><br>최근 1시간 VPN 접속 나라: {vpn}</p>"

def dashboard(s, notice=""):
    tok = f"<input type=hidden name=csrf value={s['csrf']}>"
    out = f"{admin_payments(tok)}{code_admin(tok)}{country_lines()}<h2>계정 관리</h2>{notice}<form method=post action=/admin/create>{tok}<input name=name placeholder='새 ID(영문,숫자)' pattern='[A-Za-z0-9_-]{{3,32}}' required> <select name=days><option value=7>7일<option value=30>30일</select> <select name=gb>{quota_options(None)}</select> <input name=password placeholder='비밀번호(비우면 자동)' minlength=8 maxlength=128> <button>계정 만들기</button></form>"
    for u in q("SELECT * FROM users ORDER BY name"):
        n = html.escape(u["name"])
        state = "정지" if not u["active"] else "만료" if u["expires"] <= time.time() else "사용 중"
        btn = "".join(f"<form method=post action=/admin/do>{tok}<input type=hidden name=name value='{n}'><button name=action value={a}>{t}</button></form> "
            for a, t in [("add7", "+7일"), ("add30", "+30일"), ("toggle", "정지/해제"), ("reset_device", "기기 초기화")])
        used = q("SELECT count(*) AS n FROM devices WHERE name=?", (u["name"],))[0]["n"]
        opts = "".join(f"<option value={i}{' selected' if i == u['max_devices'] else ''}>{i}대" for i in range(1, 11))
        limitf = f"<form method=post action=/admin/do>{tok}<input type=hidden name=name value='{n}'><select name=limit>{opts}</select> <button name=action value=set_limit>기기 수 변경</button></form>"
        dele = f"<form method=post action=/admin/do onsubmit=\"return confirm('삭제할까요?')\">{tok}<input type=hidden name=name value='{n}'><button name=action value=delete>삭제</button></form>"
        pwf = f"<form method=post action=/admin/do>{tok}<input type=hidden name=name value='{n}'><input name=password placeholder='새 비밀번호(비우면 자동)' minlength=8 maxlength=128> <button name=action value=reset_pw>비번 변경</button></form>"
        quotaf = f"<form method=post action=/admin/do>{tok}<input type=hidden name=name value='{n}'><select name=gb>{quota_options(u['quota_set'])}</select> <button name=action value=set_quota>데이터양 저장</button> <button name=action value=reset_used>사용량 0으로</button></form>"
        out += f"<div class=u><b>{n}</b> · {state}<br>만료 {time.strftime('%Y-%m-%d %H:%M', time.gmtime(u['expires'] + 32400))} · 기기 {used}/{device_limit(u)}대<br>데이터 {usage_text(u)}{' (관리자 지정)' if u['quota_set'] is not None else ''}{' · <b style=color:red>구독 링크 차단됨</b>' if u['blocked'] else ''}{f" · 돌려쓰기 감지 {u['strikes']}회" if u['strikes'] else ''}<br>{btn}{dele}<br>{limitf}<br>{quotaf}<br>{pwf}</div>"
    out += f"<h3>관리자 비밀번호 변경</h3><form method=post action=/admin/password>{tok}<input type=password name=old placeholder='현재 비밀번호' required> <input type=password name=new placeholder='새 비밀번호(12자 이상)' minlength=12 maxlength=128 required> <button>변경</button></form><br>"
    return page(out + f"<form method=post action=/admin/logout>{tok}<button>로그아웃</button></form>")

@app.post("/admin/login")
def admin_login(req: Request, password: str = Form(...)):
    # 접속 주소별로 제한한다. 남이 틀린 비밀번호를 반복해도 관리자가 잠기지 않는다.
    key = ("admin", req.client.host)
    throttle(key)
    a = q("SELECT * FROM admin WHERE id=1")[0]
    try:
        ph.verify(a["pw"], password)
    except Exception:
        fails[key].append(time.time())
        raise HTTPException(401, "로그인 실패")
    sid = secrets.token_urlsafe(32)
    q("INSERT INTO sessions VALUES(?,?,?)", (sha(sid), secrets.token_urlsafe(24), int(time.time()) + 1800))
    r = RedirectResponse("/admin", 303)
    r.set_cookie("sid", sid, httponly=True, secure=True, samesite="strict", max_age=1800)
    return r

def checked(req, csrf):
    s = session(req)
    if not s or not hmac.compare_digest(s["csrf"].encode(), csrf.encode()):
        raise HTTPException(403, "다시 로그인하세요.")
    return s

def name_taken(name):
    """쓰는 중인 아이디와, 삭제됐지만 결제 내역이 남은 아이디는 다시 만들 수 없다."""
    return bool(q("SELECT 1 FROM users WHERE lower(name)=lower(?) UNION SELECT 1 FROM payments WHERE lower(name)=lower(?)", (name, name)))

def show_pw(s, name, pw):
    return dashboard(s, f"<p class=u>ID <b>{html.escape(name)}</b> / 비밀번호 <b>{html.escape(pw)}</b><br>지금만 보입니다.</p>")

@app.post("/admin/create")
def create(req: Request, csrf: str = Form(...), name: str = Form(..., pattern="^[A-Za-z0-9_-]{3,32}$"), days: int = Form(..., ge=1, le=365), password: str = Form("", max_length=128), gb: str = Form("auto", max_length=6)):
    s = checked(req, csrf)
    if gb != "auto" and not (gb.isdigit() and int(gb) <= 100000): return dashboard(s, "<p>데이터양을 다시 골라 주세요.</p>")
    if name_taken(name): return dashboard(s, "<p>이미 있거나 결제 내역이 남은 ID입니다.</p>")
    if password and len(password) < 8: return dashboard(s, "<p>비밀번호는 8자 이상이어야 합니다.</p>")
    pw = password or secrets.token_urlsafe(9)
    q("INSERT INTO users(name,pw,uuid,expires) VALUES(?,?,?,?)", (name, ph.hash(pw), str(uuid.uuid4()), int(time.time()) + days * 86400))
    q("UPDATE users SET quota_set=? WHERE name=?", (None if gb == "auto" else int(gb), name))
    q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), "create", name))
    return show_pw(s, name, pw)

@app.post("/admin/do")
def do(req: Request, csrf: str = Form(...), name: str = Form(...), action: str = Form(...), password: str = Form("", max_length=128), limit: int = Form(1, ge=1, le=10), gb: str = Form("", max_length=6)):
    s = checked(req, csrf)
    pw = None
    if action in ("add7", "add30"):
        q("UPDATE users SET trial=0 WHERE name=?", (name,))  # 관리자가 연장하면 정식 계정
        q("UPDATE users SET expires=max(expires,?)+? WHERE name=?", (int(time.time()), int(action[3:]) * 86400, name))
    elif action == "toggle":
        q("UPDATE users SET active=1-active WHERE name=?", (name,))
    elif action == "reset_device":
        q("DELETE FROM devices WHERE name=?", (name,))
        q("UPDATE users SET device=NULL, token=NULL, uuid=? WHERE name=?", (str(uuid.uuid4()), name))
    elif action == "set_limit":
        q("UPDATE users SET max_devices=? WHERE name=?", (limit, name))
        for u in q("SELECT * FROM users WHERE name=?", (name,)): enforce_limit(u)
    elif action == "set_quota":
        if gb != "auto" and not (gb.isdigit() and int(gb) <= 100000): return dashboard(s, "<p>데이터양을 다시 골라 주세요.</p>")
        q("UPDATE users SET quota_set=? WHERE name=?", (None if gb == "auto" else int(gb), name))
    elif action == "unlimited":
        q("UPDATE users SET quota_set=0 WHERE name=?", (name,))
    elif action == "auto_quota":
        q("UPDATE users SET quota_set=NULL WHERE name=?", (name,))
    elif action == "reset_used":
        q("UPDATE users SET used=0 WHERE name=?", (name,))
    elif action == "reset_pw":
        if password and len(password) < 8: return dashboard(s, "<p>비밀번호는 8자 이상이어야 합니다.</p>")
        pw = password or secrets.token_urlsafe(9)
        q("DELETE FROM devices WHERE name=?", (name,))
        q("UPDATE users SET pw=?, token=NULL, uuid=?, sub=NULL, sub_uuid=NULL WHERE name=?", (ph.hash(pw), str(uuid.uuid4()), name))
        q("DELETE FROM web WHERE name=?", (name,))
    elif action == "delete":
        q("DELETE FROM users WHERE name=?", (name,))
        q("DELETE FROM devices WHERE name=?", (name,))
        q("DELETE FROM addons WHERE name=?", (name,))
        q("DELETE FROM quotas WHERE name=?", (name,))
        q("DELETE FROM web WHERE name=?", (name,))
    else:
        raise HTTPException(400)
    q("INSERT INTO audit VALUES(?,?,?)", (int(time.time()), action, name))
    sync_xray()
    return show_pw(s, name, pw) if pw else RedirectResponse("/admin", 303)

@app.post("/admin/password")
def admin_password(req: Request, csrf: str = Form(...), old: str = Form(..., max_length=128), new: str = Form(..., min_length=12, max_length=128)):
    s = checked(req, csrf)
    throttle("admin")
    try:
        ph.verify(q("SELECT pw FROM admin WHERE id=1")[0]["pw"], old)
    except Exception:
        fails["admin"].append(time.time())
        return dashboard(s, "<p>현재 비밀번호가 틀렸습니다.</p>")
    q("UPDATE admin SET pw=? WHERE id=1", (ph.hash(new),))
    q("DELETE FROM sessions WHERE sid<>?", (s["sid"],))
    return dashboard(s, "<p>관리자 비밀번호를 바꿨습니다.</p>")

@app.post("/admin/logout")
def logout(req: Request, csrf: str = Form(...)):
    s = checked(req, csrf)
    q("DELETE FROM sessions WHERE sid=?", (s["sid"],))
    return RedirectResponse("/admin", 303)

# ---- 웹 로그인과 내 계정 ----
def web_session(req):
    r = q("SELECT web.* FROM web JOIN users ON users.name=web.name WHERE sid=? AND web.expires>?", (sha(req.cookies.get("uid", "")), int(time.time())))
    return r[0] if r else None

def account_page(body, status=200):
    r = HTMLResponse(f"""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Bluepine 내 계정</title>
<style>*{{box-sizing:border-box;margin:0;padding:0}}body{{background:#F5F8FF;color:#16213A;font:16px/1.65 system-ui,"Apple SD Gothic Neo",sans-serif;max-width:520px;margin:0 auto;padding:24px 16px;word-break:keep-all}}
a{{color:#2F6BFF;text-decoration:none}}h1{{font-size:24px;margin:14px 0}}h2{{font-size:17px;margin-bottom:6px}}
.card{{background:#fff;border:1px solid #E3E9F4;border-radius:18px;padding:18px;margin-top:12px}}.row{{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid #EAEFF7}}
small{{display:block;color:#6B7890}}input{{width:100%;margin-top:8px;padding:13px;border-radius:12px;border:1px solid #DCE3F0;font:inherit}}
button,.btn{{display:inline-block;border:0;border-radius:11px;padding:10px 16px;background:#2F6BFF;color:#fff;font:700 15px system-ui,sans-serif;cursor:pointer}}.sub{{background:#F1F4FA;color:#16213A}}.full{{width:100%;margin-top:10px}}
.big{{font-size:30px;font-weight:800}}.err{{color:#B0243A;margin-top:8px}}.ok{{color:#0E6B45;margin-top:8px}}</style>
<a href=/get><b>🌲 Bluepine</b></a>{body}</html>""", status)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Frame-Options"] = "DENY"
    return r

def login_page(notice="", status=200):
    return account_page(f"""<h1>로그인</h1><div class=card><form method=post action=/login><input name=name placeholder="아이디" autocomplete=username required maxlength=32>
<input name=password type=password placeholder="비밀번호" autocomplete=current-password required maxlength=128><button class=full>로그인</button></form>{notice}</div>
<div class=card><h2>이용권 코드</h2><small>로그인하지 않아도 돼요. 이미 계정이 있으면 아이디를 적고, 없으면 비워 두세요. 새 계정을 바로 만들어 드려요.</small><form method=post action=/login><input name=name placeholder="아이디 (있는 경우)" maxlength=32 autocapitalize=none><input name=code placeholder="XXXX-XXXX-XXXX" required maxlength=60 autocapitalize=characters><button class=full>코드 사용</button></form></div>
<div class=card><details><summary>비밀번호를 잊었어요</summary><small>가입할 때나 내 계정에서 이메일을 등록한 계정만 찾을 수 있어요.</small><form method=post action=/login><input name=name placeholder="아이디" required maxlength=32 autocapitalize=none><input name=email type=email placeholder="등록한 이메일" required maxlength=120><button class=full>번호 받기</button></form></details></div>
<p style=margin-top:14px>계정이 없나요? <a href=/get#signup>7일 무료로 만들기</a></p>""", status)

def client(req): return req.headers.get("x-client-ip") or req.client.host

def check_password(req, name, password):
    key = (client(req), name)
    throttle(key)
    rows = q("SELECT * FROM users WHERE name=?", (name,))
    try:
        ph.verify(rows[0]["pw"] if rows else DUMMY, password)
        if not rows: raise ValueError
    except Exception:
        fails.setdefault(key, []).append(time.time())
        return None
    return rows[0]

def code_signup(req, code, existing=""):
    """로그인 없이 코드를 쓴다. 아이디를 적으면 그 계정에, 비우면 새 계정에 적용한다."""
    key = (client(req), "code")
    throttle(key)
    if not q("SELECT 1 FROM codes WHERE hash=? AND used_by IS NULL", (code_hash(code),)):
        fails.setdefault(key, []).append(time.time())
        return login_page("<p class=err>없거나 이미 쓴 코드예요.</p>", 400)
    if existing:  # 비밀번호를 확인하지 않았으므로 로그인시키거나 계정 정보를 보여주지 않는다
        rows = q("SELECT name FROM users WHERE lower(name)=lower(?)", (existing,))
        if len(rows) != 1: return login_page("<p class=err>없는 아이디예요. 다시 확인해 주세요. 코드는 아직 쓰지 않았어요.</p>", 400)
        error = redeem(req, rows[0]["name"], code)
        if error: return login_page(f"<p class=err>{error}</p>", 400)
        try: sync_xray()
        except Exception as e: print("sync failed:", e)
        return login_page(f"<p class=ok>{html.escape(rows[0]['name'])} 계정에 코드를 적용했어요!</p>")
    name = "bp" + "".join(secrets.choice(CODE_CHARS) for _ in range(8)).lower()
    while name_taken(name): name += secrets.choice("23456789")
    password = "".join(secrets.choice(CODE_CHARS) for _ in range(10)).lower()
    q("INSERT INTO users(name,pw,uuid,expires,max_devices,trial) VALUES(?,?,?,0,1,1)", (name, ph.hash(password), str(uuid.uuid4())))
    error = redeem(req, name, code)
    if error:
        q("DELETE FROM users WHERE name=?", (name,))
        return login_page(f"<p class=err>{error}</p>", 400)
    token = secrets.token_urlsafe(24)
    q("UPDATE users SET sub=?, sub_uuid=? WHERE name=?", (token, str(uuid.uuid4()), name))
    try: sync_xray()
    except Exception as e: print("sync failed:", e)  # 1분 안에 다시 맞춰진다
    u = q("SELECT * FROM users WHERE name=?", (name,))[0]
    app_note = "" if u["linkonly"] else "<small>Bluepine 앱에도 이 아이디와 비밀번호로 로그인해요.</small>"
    r = account_page(f"""<h1>코드를 적용했어요!</h1>
<div class=card><p class=err>아이디와 비밀번호는 지금만 보여요. 꼭 적어 두거나 캡처하세요.</p><p>아이디: <b>{name}</b><br>비밀번호: <b>{password}</b></p><small>{day(u['expires'])}까지</small>{app_note}</div>
<div class=card><h2>구독 링크</h2><input readonly value='{SUB_URL}/sub/{token}' onclick=this.select()><small>Hiddify·v2rayNG 같은 앱에 넣어 쓰세요. 다른 사람과 나눠 쓰면 링크가 차단돼요. 재발급하면 예전 링크는 끊겨요.</small></div>
<a class='btn full' style=text-align:center href=/me>내 계정으로 가기</a>""")
    r.set_cookie("uid", web_login(name).headers["set-cookie"].split("uid=")[1].split(";")[0], httponly=True, secure=True, samesite="lax", max_age=7 * 86400)
    return r

@app.get("/login")
def login_form(req: Request):
    return RedirectResponse("/me", 303) if web_session(req) else login_page()

def web_login(name):
    sid = secrets.token_urlsafe(32)
    q("DELETE FROM web WHERE expires<?", (int(time.time()),))
    q("INSERT INTO web VALUES(?,?,?,?)", (sha(sid), name, secrets.token_urlsafe(24), int(time.time()) + 7 * 86400))
    r = RedirectResponse("/me", 303)
    r.set_cookie("uid", sid, httponly=True, secure=True, samesite="lax", max_age=7 * 86400)
    return r

@app.post("/login")
def web_login_post(req: Request, name: str = Form("", max_length=32), password: str = Form("", max_length=128), code: str = Form("", max_length=60),
                   email: str = Form("", max_length=120), ticket: str = Form("", max_length=40), code_mail: str = Form("", max_length=10)):
    if ticket:
        if len(password) < 8: return reset_page(ticket, "<p class=err>새 비밀번호는 8자 이상이에요.</p>")
        w = take_code("reset", ticket, code_mail)
        if not w:
            if ticket in pending: return reset_page(ticket, "<p class=err>번호가 틀렸어요.</p>")
            return login_page("<p class=err>시간이 지났거나 너무 많이 틀렸어요. 다시 신청해 주세요.</p>", 400)
        set_password(w["name"], password)
        sync_xray()
        return login_page("<p class=ok>비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.</p>")
    if email:
        if not verify.mail_on(): return login_page("<p class=err>메일 기능이 아직 준비 중이에요.</p>", 400)
        if not mail_slot(sha(client(req))): return login_page("<p class=err>잠시 뒤에 다시 해 주세요.</p>", 429)
        rows = q("SELECT name FROM users WHERE lower(name)=lower(?) AND mail=?", (name.strip(), mail_sha(email)))
        to = email.strip() if rows and mail_slot("to:" + rows[0]["name"]) else ""
        return reset_page(mail_code("reset", rows[0]["name"] if rows else "", to))
    if code: return code_signup(req, code, name.strip())  # 중계 서버가 허용한 주소(/login)를 같이 쓴다
    u = check_password(req, name, password)
    return web_login(u["name"]) if u else login_page("<p class=err>아이디 또는 비밀번호가 틀렸어요.</p>", 401)

def day(t): return time.strftime("%Y-%m-%d", time.gmtime(t + 32400))

def sub_card(u, tok):
    """v2rayNG, Hiddify 같은 외부 앱(아이폰 포함)에 넣는 주소."""
    if (u["trial"] and not u["zh"]) or u["expires"] <= time.time(): return "<p><small>유료 이용권을 쓰는 중에 만들 수 있어요.</small></p>"
    # 중계 서버가 허용한 주소(/me/remove)를 같이 쓴다
    def button(text): return f"<form method=post action=/me/remove>{tok}<input type=hidden name=device value=sub-link><button class=full>{text}</button></form>"
    note = "<small>Hiddify·v2rayNG 같은 앱에 넣어 쓰세요. 다른 사람과 나눠 쓰면 링크가 차단돼요. 재발급하면 예전 링크는 끊겨요.</small>"
    if not u["sub"]: return note + button("링크 만들기")
    warn = "<p class=err>여러 곳에서 동시에 써서 링크가 차단됐어요. 재발급해 주세요.</p>" if u["blocked"] else ""
    awg = ""
    if not u["blocked"]:
        url = f"{SUB_URL}/sub/{u['sub']}/awg"
        shared = "" if u["linkonly"] else "<br>Bluepine 앱과 키를 같이 써서 동시에는 안 돼요. 재발급하면 앱도 다시 로그인해야 하고, 다른 폰에서 앱에 로그인하면 파일을 다시 받아 주세요."
        files = "<br>".join(f"{html.escape(n)}: <a href='{url}/{i}'>기본</a> · <a href='{url}/{i}?v=1'>예비 1</a> · <a href='{url}/{i}?v=2'>예비 2</a>" for i, (n, _) in enumerate(awg_confs(u)))
        if files: awg = f"<p><b>AmneziaWG 설정 파일</b><br>{files}<br><small>AmneziaWG 앱에서 파일로 가져오세요. 안 붙으면 예비 1, 예비 2 순서로 써 보세요. 한 번에 한 기기에서만 연결돼요. 남에게 주지 마세요.{shared}</small></p>"
    return f"{warn}<input readonly value='{SUB_URL}/sub/{u['sub']}' onclick=this.select()>{note}{awg}{button('재발급')}"

def me_page(s, notice=""):
    now = int(time.time())
    u = q("SELECT * FROM users WHERE name=?", (s["name"],))[0]
    tok = f"<input type=hidden name=csrf value={s['csrf']}>"
    left = max(0, -(-(u["expires"] - now) // 86400))
    state = "정지됨" if not u["active"] else "만료됨" if u["expires"] <= now else "무료 체험 중" if u["trial"] else "이용 중"
    devices = q("SELECT * FROM devices WHERE name=? ORDER BY last DESC", (u["name"],))
    rows = "".join(f"<div class=row><div><b>{html.escape(d['label'] or '이름 없는 기기')}</b><small>마지막 사용 {time.strftime('%m-%d %H:%M', time.gmtime(d['last'] + 32400))}</small></div><form method=post action=/me/remove>{tok}<input type=hidden name=device value={d['device']}><button class=sub>로그아웃</button></form></div>" for d in devices) or "<p><small>로그인한 기기가 없어요. 앱에서 로그인하면 여기에 보여요.</small></p>"
    extra = "".join(f"<div class=row><span>기기 {a['count']}대 추가</span><small>{day(a['until'])}까지</small></div>" for a in q("SELECT * FROM addons WHERE name=? AND until>? ORDER BY until", (u["name"], now)))
    states = {"pending": "확인 중", "approve": "완료", "reject": "거절", "refund_req": "환불 신청됨", "refunded": "환불 완료"}
    def refund_form(p):
        if p["status"] != "approve" or p["depositor"].startswith(CODE_TAG): return ""
        return f"<details><summary>환불 신청 (지금 약 {refund_amount(p):,}원)</summary><form method=post action=/me/refund>{tok}<input type=hidden name=pid value={p['id']}><input name=contact placeholder='연락받을 이메일 또는 카톡 ID' required maxlength=60><button class=full>신청하기</button></form></details>"
    pays = "".join(f"<div class=row><div><b>{product(p['months'], p['addon'], p['quota'], p['extra'], p['link'])[0]}</b><small>{day(p['at'])} · {product(p['months'], p['addon'], p['quota'], p['extra'], p['link'])[1]:,}원</small></div><span>{states.get(p['status'], p['status'])}</span></div>{refund_form(p)}" for p in q("SELECT * FROM payments WHERE name=? ORDER BY at DESC LIMIT 10", (u["name"],))) or "<p><small>결제 내역이 없어요.</small></p>"
    prices = " · ".join(f"{PLANS[m][0]} {won:,}<i></i>원" for m, won in ADDON.items())
    add = "<a class='btn full' style=text-align:center href='/pay?addon=1'>기기 추가하기</a>" if not u["trial"] and u["expires"] > now else "<p><small>유료 이용권을 쓰는 중에 살 수 있어요.</small></p>"
    mail_card = f"<div class=card><h2>복구 이메일</h2><small>{'등록했어요. 바꾸려면 새 주소를 적어 주세요.' if u['mail'] else '등록하면 비밀번호를 잊었을 때 찾을 수 있어요. (선택)'}</small><form method=post action=/me/remove>{tok}<input type=hidden name=device value=mail><input name=contact type=email placeholder=email@example.com required maxlength=60><button class=full>번호 받기</button></form></div>" if verify.mail_on() else ""
    return account_page(f"""<h1>{html.escape(u['name'])}님</h1>{notice}
<div class=card><small>{state} · {day(u['expires'])}까지</small><div class=big>{left}일 남음</div><a class='btn full' style=text-align:center href=/pay>이용 기간 연장</a></div>
<div class=card><h2>이번 달 데이터</h2><div class=big>{usage_text(u)}</div><small>{day((u['period'] or now) + MONTH)}에 새로 채워져요.</small></div>
<div class=card><h2>이용권 코드</h2><form method=post action=/me/remove>{tok}<input type=hidden name=device value=redeem><input name=contact placeholder="XXXX-XXXX-XXXX" required maxlength=60 autocapitalize=characters><button class=full>코드 사용</button></form></div>
<div class=card><h2>구독 링크</h2>{sub_card(u, tok)}</div>
<div class=card><h2>로그인한 기기 {len(devices)} / {device_limit(u)}대</h2>{rows}<form method=post action=/me/logout-all>{tok}<button class='sub full'>모든 기기 로그아웃</button></form></div>
<div class=card><h2>기기 추가</h2><small>1대당 {prices}</small>{extra}{add}</div>
<div class=card><h2>앱 받기</h2><a href=/download/bluepine.apk>Android</a> · <a href=/download/bluepine-windows.zip>Windows</a></div>
<div class=card><h2>결제 내역</h2>{pays}</div>
{mail_card}<div class=card><h2>비밀번호 변경</h2><form method=post action=/me/password>{tok}<input type=password name=old placeholder="현재 비밀번호" required maxlength=128><input type=password name=new placeholder="새 비밀번호 (8자 이상)" required minlength=8 maxlength=128><button class=full>변경</button></form></div>
<form method=post action=/me/signout>{tok}<button class='sub full'>웹에서 로그아웃</button></form>""")

@app.get("/me")
def me(req: Request):
    s = web_session(req)
    return me_page(s) if s else RedirectResponse("/login", 303)

@app.post("/me/{action}")
def me_do(action: str, req: Request, csrf: str = Form(""), device: str = Form("", max_length=64), pid: int = Form(0), contact: str = Form("", max_length=60), old: str = Form("", max_length=128), new: str = Form("", max_length=128)):
    s = web_session(req)
    if not s: return RedirectResponse("/login", 303)
    if not hmac.compare_digest(s["csrf"].encode(), csrf.encode()): raise HTTPException(403)
    name = s["name"]
    if action == "signout":
        q("DELETE FROM web WHERE sid=?", (s["sid"],))
        r = RedirectResponse("/login", 303); r.delete_cookie("uid")
        return r
    if action == "remove" and device == "redeem":
        error = redeem(req, name, contact)
        if not error: sync_xray()
        return me_page(s, f"<p class={'err' if error else 'ok'}>{error or '코드를 적용했어요!'}</p>")
    if action == "remove" and device == "mail":
        to = contact.strip()
        if not verify.mail_on() or not re.fullmatch(MAIL_RE, to): return me_page(s, "<p class=err>이메일 주소를 확인해 주세요.</p>")
        if not mail_slot(sha(client(req)), "to:" + name): return me_page(s, "<p class=err>잠시 뒤에 다시 해 주세요.</p>")
        key = mail_code("add", name, to)
        return me_page(s, f"<p class=ok>메일로 보낸 6자리 번호를 입력해 주세요.</p><form method=post action=/me/remove><input type=hidden name=csrf value={s['csrf']}><input type=hidden name=device value=mail-code><input type=hidden name=contact value={key}><input name=old inputmode=numeric maxlength=6 placeholder=000000 required><button class=full>확인</button></form>")
    if action == "remove" and device == "mail-code":
        w = pending.get(contact)
        w = take_code("add", contact, old) if w and w["name"] == name else None
        if not w: return me_page(s, "<p class=err>번호가 틀렸거나 시간이 지났어요. 이메일 등록을 다시 해 주세요.</p>")
        q("UPDATE users SET mail=? WHERE name=?", (w["mail"], name))
        return me_page(s, "<p class=ok>복구 이메일을 등록했어요.</p>")
    if action == "remove" and device == "sub-link":
        u = q("SELECT * FROM users WHERE name=?", (name,))[0]
        if (u["trial"] and not u["zh"]) or not u["active"] or u["expires"] <= time.time(): return me_page(s, "<p class=err>유료 이용권을 쓰는 중에만 만들 수 있어요.</p>")
        q("UPDATE users SET sub=?, sub_uuid=?, blocked=0 WHERE name=?", (secrets.token_urlsafe(24), str(uuid.uuid4()), name))
        if u["linkonly"] or u["sub"]:  # 재발급이면 AmneziaWG 키도 새로. 예전에 내려받은 파일이 끊긴다
            q("UPDATE users SET uuid=? WHERE name=?", (str(uuid.uuid4()), name))
        if u["sub"] and not u["linkonly"]:  # 앱은 로그인할 때만 키를 받으므로 다시 로그인하게 한다
            q("DELETE FROM devices WHERE name=?", (name,))
            q("UPDATE users SET device=NULL, token=NULL WHERE name=?", (name,))
        link_ips.pop(name, None); link_since.pop(name, None)
        msg = "구독 링크를 새로 만들었어요."
    elif action == "remove":
        q("DELETE FROM devices WHERE name=? AND device=?", (name, device))
        if not q("SELECT 1 FROM devices WHERE name=?", (name,)): q("UPDATE users SET uuid=? WHERE name=?", (str(uuid.uuid4()), name))
        msg = "기기를 로그아웃했어요."
    elif action == "logout-all":
        q("DELETE FROM devices WHERE name=?", (name,))
        q("UPDATE users SET uuid=? WHERE name=?", (str(uuid.uuid4()), name))
        msg = "모든 기기를 로그아웃했어요."
    elif action == "refund":
        if not contact.strip(): return me_page(s, "<p class=err>연락받을 곳을 적어 주세요.</p>")
        if not q("SELECT 1 FROM payments WHERE id=? AND name=? AND status='approve' AND hash NOT LIKE 'code:%'", (pid, name)): return me_page(s, "<p class=err>환불을 신청할 수 없는 결제예요.</p>")
        q("UPDATE payments SET status='refund_req', contact=? WHERE id=?", (contact.strip(), pid))
        return me_page(s, "<p class=ok>환불 신청을 받았어요. 남겨 주신 곳으로 연락드릴게요.</p>")
    elif action == "password":
        if len(new) < 8: return me_page(s, "<p class=err>새 비밀번호는 8자 이상이에요.</p>")
        if not check_password(req, name, old): return me_page(s, "<p class=err>현재 비밀번호가 틀렸어요.</p>")
        set_password(name, new, s["sid"])
        msg = "비밀번호를 바꿨어요. 앱에서 다시 로그인해 주세요."
    else:
        raise HTTPException(404)
    sync_xray()
    return me_page(s, f"<p class=ok>{msg}</p>")

def expire_loop():
    while True:
        try:
            record(*collect())
            detect_sharing()
            roll_periods()
            for u in q("SELECT * FROM users"): enforce_limit(u)
            sync_xray()
        except Exception as e: print("sync failed:", e)
        time.sleep(60)

# ---- 다운로드 페이지와 업데이트 배포 ----
REPO = os.environ.get("RELEASE_REPO", "ohseobin/vpn-app")
RELEASES = os.environ.get("VPN_RELEASES", os.path.join(os.path.dirname(DB), "releases"))
PUBLIC = os.environ.get("PUBLIC_URL", "https://get.delistapp.com")
ISSUER = "https://token.actions.githubusercontent.com"
FILES = {"apk": ("bluepine.apk", "build-apk", "application/vnd.android.package-archive"),
         "windows": ("bluepine-windows.zip", "build-windows", "application/zip")}

def github_keys():
    with urllib.request.urlopen(ISSUER + "/.well-known/jwks", timeout=10) as r:
        return json.load(r)["keys"]

def b64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def github_claims(token, workflow):
    """GitHub Actions가 서명한 토큰만 받는다. 서버에 비밀번호나 키를 따로 넣을 필요가 없다."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    try:
        head, body, sig = token.split(".")
        h = json.loads(b64(head))
        key = next(k for k in github_keys() if k["kid"] == h["kid"])
        pub = rsa.RSAPublicNumbers(int.from_bytes(b64(key["e"]), "big"), int.from_bytes(b64(key["n"]), "big")).public_key()
        if h["alg"] != "RS256": raise ValueError
        pub.verify(b64(sig), f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
        c = json.loads(b64(body))
        ok = (c["iss"] == ISSUER and c["aud"] == "bluepine-publish" and c["exp"] > time.time()
              and c["repository"] == REPO and c["ref"] == "refs/heads/main" and c["workflow"] == workflow)
        if ok: return c
    except Exception:
        pass
    raise HTTPException(401, "Not allowed")

def releases():
    try:
        with open(os.path.join(RELEASES, "version.json")) as f: return json.load(f)
    except (OSError, ValueError):
        return {}

@app.post("/api/publish/{kind}")
async def publish(kind: str, req: Request):
    if kind not in FILES: raise HTTPException(404)
    name, workflow, _ = FILES[kind]
    claims = github_claims(req.headers.get("authorization", "").removeprefix("Bearer "), workflow)
    version = int(claims["run_number"])
    if version < releases().get(kind, {}).get("version", 0): raise HTTPException(409, "Older version")
    os.makedirs(RELEASES, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=RELEASES)
    try:
        digest, size = hashlib.sha256(), 0
        with os.fdopen(fd, "wb") as f:
            async for chunk in req.stream():
                size += len(chunk)
                if size > 250_000_000: raise HTTPException(413)
                digest.update(chunk); f.write(chunk)
        if not size: raise HTTPException(400)
        os.replace(tmp, os.path.join(RELEASES, name))
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    info = releases()
    info[kind] = {"version": version, "sha256": digest.hexdigest(), "size": size}
    with open(os.path.join(RELEASES, "version.json"), "w") as f: json.dump(info, f)
    return info[kind]

@app.get("/api/version")
def version():
    return {k: {**v, "url": f"{PUBLIC}/download/{FILES[k][0]}"} for k, v in releases().items()}

@app.get("/download/{name}")
def download(name: str):
    for kind, (file, _, mime) in FILES.items():
        if name == file and kind in releases():
            return FileResponse(os.path.join(RELEASES, file), media_type=mime, filename=file)
    raise HTTPException(404)

CAPTCHA = os.environ.get("CAPTCHA", "0") == "1"
pending = {}  # 이메일 인증을 기다리는 가입. 메모리에만 10분
mails = {}  # 접속 주소 해시 -> 메일 보낸 시각들
signups = {}  # 접속 주소 해시 -> 가입 시각. 메모리에만 두고 디스크에는 남기지 않는다.
SIGNUPS_PER_DAY = 30

MAIL_RE = r"[^@\s]+@[^@\s]+\.[^@\s]+"

def mail_sha(email): return sha("mail:" + email.strip().lower())

def mail_slot(*keys):
    """메일을 더 보내도 되면 True. 열쇠(접속 주소, 계정)마다 한 시간에 5통."""
    now = time.time()
    for k in [k for k, v in pending.items() if v["until"] < now]: pending.pop(k, None)
    for k in [k for k, v in mails.items() if not v or now - v[-1] > 3600]: mails.pop(k, None)
    for k in keys:
        mails[k] = [t for t in mails.get(k, []) if now - t < 3600]
        if len(mails[k]) >= 5: return False
    if len(pending) >= 500: return False
    for k in keys: mails[k].append(now)
    return True

def mail_code(kind, name, to):
    """번호표를 만들고 번호를 메일로 보낸다. to가 없으면 번호표만(맞는 계정인지 드러나지 않게)."""
    number, key = f"{secrets.randbelow(1000000):06d}", secrets.token_urlsafe(16)
    pending[key] = {"kind": kind, "name": name, "mail": mail_sha(to) if to else "", "code": number if to else "-", "until": time.time() + 600, "tries": 0}
    def send():
        try: verify.send_code(to, number)
        except Exception as e: print("mail failed:", type(e).__name__)
    if to: threading.Thread(target=send, daemon=True).start()
    return key

def take_code(kind, ticket, code):
    """번호가 맞으면 번호표 내용, 틀리면 None. 다섯 번 틀리면 버린다."""
    w = pending.get(ticket)
    if not w or w.get("kind") != kind or w["until"] < time.time(): return None
    if not hmac.compare_digest(w["code"].encode(), code.strip().encode()):
        w["tries"] += 1
        if w["tries"] >= 5: pending.pop(ticket, None)
        return None
    return pending.pop(ticket)

def reset_page(key, notice=""):
    return login_page(f"""<p class=ok>아이디와 이메일이 맞으면 번호를 보냈어요. 10분 안에 입력해 주세요.</p>{notice}<form method=post action=/login><input type=hidden name=ticket value={key}><input name=code_mail inputmode=numeric maxlength=6 placeholder="메일로 받은 6자리" required autocomplete=one-time-code><input name=password type=password placeholder="새 비밀번호 (8자 이상)" autocomplete=new-password required minlength=8 maxlength=128><button class=full>비밀번호 바꾸기</button></form>""")

def set_password(name, password, keep=""):
    """비밀번호를 바꾸고 앱·구독 링크·다른 웹 로그인을 모두 끊는다."""
    q("UPDATE users SET pw=?, uuid=?, sub=NULL, sub_uuid=NULL WHERE name=?", (ph.hash(password), str(uuid.uuid4()), name))
    q("DELETE FROM devices WHERE name=?", (name,))
    q("DELETE FROM web WHERE name=? AND sid<>?", (name, keep))

def code_form(key, notice):
    return f"""{notice}<form method=post action=/signup style="max-width:360px;margin:12px auto 0"><input type=hidden name=ticket value={key}><input name=code inputmode=numeric maxlength=6 placeholder="000000" required autocomplete=one-time-code><button>확인 / Verify</button></form>"""

@app.post("/signup")
def signup(req: Request, name: str = Form("", max_length=64), password: str = Form("", max_length=128), lang: str = Form("", max_length=4),
           cid: str = Form("", max_length=40), answer: str = Form("", max_length=10), email: str = Form("", max_length=120), ticket: str = Form("", max_length=40), code: str = Form("", max_length=10)):
    wait = None
    if ticket:  # 2단계: 메일로 받은 번호
        wait = pending.get(ticket)
        if not wait or "kind" in wait or wait["until"] < time.time():
            return get_page("<p class=err>시간이 지났어요. 다시 가입해 주세요.<br>Expired, please sign up again.</p>", 400)
        if not hmac.compare_digest(wait["code"].encode(), code.strip().encode()):
            wait["tries"] += 1
            if wait["tries"] >= 5: pending.pop(ticket, None)
            return get_page(code_form(ticket, "<p class=err>번호가 틀렸어요.<br>Wrong code.</p>"), 400)
        pending.pop(ticket, None)
        name, password, lang, email = wait["name"], "x" * 8, wait["lang"], wait["email"]
    days = 90 if lang == "zh" else 7  # 중국어 화면에서 가입하면 3개월 무료
    now = time.time()
    for k in [k for k, t in signups.items() if now - t > 86400]: signups.pop(k, None)
    who = sha(req.headers.get("x-client-ip") or req.client.host)
    def fail(ko, en): return get_page(f"<p class=err>{ko}<br>{en}<br>{SIGNUP_ZH.get(en, '')}</p>", 400)
    if not re.fullmatch("[A-Za-z0-9_-]{3,20}", name): return fail("아이디는 영문·숫자 3~20자예요.", "ID: 3-20 letters or numbers.")
    if len(password) < 8: return fail("비밀번호는 8자 이상이에요.", "Password: at least 8 characters.")
    mail_hash = mail_sha(email) if email.strip() and verify.mail_on() else ""
    if not wait:
        if CAPTCHA and not verify.captcha_ok(cid, answer): return fail("그림의 숫자가 틀렸어요.", "Wrong numbers, try again.")
        if mail_hash and not re.fullmatch(MAIL_RE, email.strip()): return fail("이메일 주소를 확인해 주세요.", "Check your email address.")
    mark = req.cookies.get("dev", "")
    if mark and q("SELECT 1 FROM browsers WHERE hash=?", (sha(mark),)): return fail("이 기기에서는 이미 무료 체험을 만들었어요.", "This device already made a free trial.")
    if who in signups: return fail("무료 체험은 하루에 한 번만 만들 수 있어요.", "One free trial per day.")
    if len(signups) >= SIGNUPS_PER_DAY: return fail("오늘 무료 체험이 마감됐어요.", "Today's free trials are full.")
    if name_taken(name): return fail("이미 있는 아이디예요.", "That ID is taken.")
    if not wait and mail_hash:
        if not mail_slot(who): return fail("잠시 뒤에 다시 해 주세요.", "Please try again later.")
        number, key = f"{secrets.randbelow(1000000):06d}", secrets.token_urlsafe(16)
        try: verify.send_code(email.strip(), number)
        except Exception as e:
            print("mail failed:", type(e).__name__)
            return fail("메일을 보내지 못했어요.", "Could not send the email.")
        pending[key] = {"name": name, "pw": ph.hash(password), "lang": lang, "email": email.strip(), "code": number, "until": now + 600, "tries": 0}
        return get_page(code_form(key, "<p class=ok>메일로 보낸 6자리 번호를 입력해 주세요.<br>Enter the 6-digit code we emailed you.</p>"))
    signups[who] = now
    try:
        q("INSERT INTO users(name,pw,uuid,expires,max_devices,trial) VALUES(?,?,?,?,1,1)", (name, wait["pw"] if wait else ph.hash(password), str(uuid.uuid4()), int(now) + days * 86400))
    except sqlite3.IntegrityError:
        return fail("이미 있는 아이디예요.", "That ID is taken.")
    q("INSERT INTO audit VALUES(?,?,?)", (int(now), "signup", name))
    if mail_hash: q("UPDATE users SET mail=? WHERE name=?", (mail_hash, name))  # 계정 복구용. 주소는 저장하지 않고 해시만
    link = ""
    if lang == "zh":  # 아이폰 등에서 Hiddify로 바로 쓸 수 있게 구독 링크를 같이 준다
        token = secrets.token_urlsafe(24)
        q("UPDATE users SET zh=1, sub=?, sub_uuid=? WHERE name=?", (token, str(uuid.uuid4()), name))
        try: sync_xray()
        except Exception as e: print("sync failed:", e)  # 1분 안에 다시 맞춰진다
        link = f"<br><br><b>Hiddify 订阅链接（iPhone / 安卓 / 电脑）</b><br><input readonly value='{SUB_URL}/sub/{token}' onclick=this.select()><br><small>复制链接，在 Hiddify 中选择“从剪贴板添加”。每月 200GB。请勿分享给他人。</small>"
    done = get_page(f"<p class=ok><b>{html.escape(name)}</b> 계정을 만들었어요! {days}일 동안 무료예요. 아래에서 앱을 받아 로그인하세요.<br>Account created. Free for {days} days: download the app below and log in.<br>账号已创建，免费 {days} 天。请在下方下载应用并登录。{link}</p>")
    mark = secrets.token_urlsafe(18)
    q("INSERT INTO browsers VALUES(?,?,?)", (sha(mark), name, int(now)))
    done.set_cookie("dev", mark, httponly=True, secure=True, samesite="lax", max_age=365 * 86400)
    return done

# ---- 개인정보처리방침 (Play 스토어 등록에 필요) ----
CONTACT = os.environ.get("CONTACT_EMAIL", "")

@app.get("/privacy")
def privacy():
    mail = f"<a href=mailto:{html.escape(CONTACT)}>{html.escape(CONTACT)}</a>" if CONTACT else "(연락처 준비 중)"
    return account_page(f"""<h1>개인정보처리방침</h1>
<div class=card><h2>모으는 정보</h2><p>아이디, 비밀번호(복원할 수 없게 변환해 저장), 기기 식별값(변환해 저장), 무료 체험 중복 확인용 쿠키(1년), 기기 모델명, 마지막 사용 시각, 이용 기간.<br>결제할 때: 입금자 이름, 결제 내역, 이체 화면 캡처, 환불 신청 시 연락처.<br>복구 이메일을 등록하면(선택): 주소는 번호 메일 발송에만 쓰고, 복원할 수 없게 변환해 저장.</p></div>
<div class=card><h2>VPN 통신</h2><p>VPN 서버의 접속 기록과 오류 기록을 끄고 운영합니다. 방문한 사이트와 통신 내용을 저장하지 않으며, 통신 데이터를 판매하거나 광고에 쓰거나 제3자에게 주지 않습니다.<br>데이터 한도를 적용하려고 계정별 사용량(바이트 수)을 저장합니다. 구독 링크를 돌려쓰는지 확인할 때만 접속 IP 주소를 쓰며, 서버 메모리에서 잠깐 비교하고 저장하지 않습니다.<br>IP 주소는 디스크나 서버 기록에 저장하지 않습니다. 남용 방지와 나라별 접속 수 확인에만 서버 메모리에서 잠깐(최대 24시간) 씁니다.</p></div>
<div class=card><h2>외부 서비스</h2><p>서버는 Amazon Web Services를 이용합니다. 앱에서 유출 확인을 켜면 입력한 이메일이 XposedOrNot에 전송됩니다(끄면 전송하지 않습니다). 연결 속도를 시험할 때 Google의 확인 주소에 접속합니다.</p></div>
<div class=card><h2>보관과 삭제</h2><p>이체 화면 캡처는 승인하거나 거절하면 삭제합니다. 계정을 삭제하면 계정·기기 정보를 지웁니다. 결제 내역, 관리 작업 기록(아이디와 시각), 무료 체험 중복 확인용 기기 식별값은 남습니다.</p></div>
<div class=card><h2>삭제 요청과 문의</h2><p>{mail}</p></div>
<div class=card><h2>Summary in English</h2><p>We store your account ID, a password hash, a hashed device identifier, device model, last-use time and payment records. VPN access and error logs are turned off; we do not store the sites you visit or your traffic, and we do not sell or share it. We count the bytes each account uses for data limits. We do not store IP addresses on disk or in logs. They are used only in memory, for up to 24 hours, to stop abuse, detect shared links and count connections by country. The optional leak check sends your email to XposedOrNot.</p></div>
<small>시행일 2026-12-30</small>""")

@app.get("/get")
def get_page_route(req: Request):
    ip = req.headers.get("x-client-ip")
    if ip: country.visit(ip)
    elif req.headers.get("cf-worker"): country.unknown = time.time()  # 중계 서버 주소를 방문자로 세지 않는다
    else: country.visit(req.client.host)
    return get_page()

MASCOT = """<div class=pet><span class=ring></span><span class=ring></span><svg viewBox="0 0 120 120" role=img aria-label="Bluepine mascot">
<g fill="#B9DCF5"><circle cx="40" cy="73" r="23"/><circle cx="61" cy="58" r="28"/><circle cx="80" cy="75" r="20"/><rect x="35" y="72" width="49" height="24" rx="12"/></g>
<g fill="#fff"><circle cx="40" cy="69" r="23"/><circle cx="61" cy="54" r="28"/><circle cx="80" cy="71" r="20"/><rect x="35" y="68" width="49" height="24" rx="12"/></g>
<circle cx="50" cy="67" r="4" fill="#3A2418"/><circle cx="70" cy="67" r="4" fill="#3A2418"/><circle cx="51.5" cy="65.5" r="1.4" fill="#fff"/><circle cx="71.5" cy="65.5" r="1.4" fill="#fff"/>
<ellipse cx="39" cy="74" rx="5.5" ry="3.6" fill="#FFA9BC"/><ellipse cx="81" cy="74" rx="5.5" ry="3.6" fill="#FFA9BC"/><path d="M53 73a7 9 0 0 0 14 0z" fill="#C4566A"/></svg></div>"""

SITE_CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{background:#fff;color:#16213A;font:16px/1.65 Pretendard,system-ui,-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;word-break:keep-all}
html{scroll-behavior:smooth}a{color:inherit;text-decoration:none}ul{list-style:none}u{text-decoration:none;color:#2F6BFF}
.ko,.zh,.ja,.ru,body.kr .en,body.cn .en,body.jp .en,body.rs .en{display:none}body.kr .ko,body.cn .zh,body.jp .ja,body.rs .ru{display:inline}
#lang{width:auto;margin:0;padding:6px 8px;border-radius:10px;font-size:14px}.chips{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-top:20px;list-style:none;padding:0}.chips li{border:1px solid #E3E9F4;border-radius:16px;padding:12px 18px;text-align:center;background:#F7F9FD}.chips i{font-style:normal;font-size:30px;display:block}.chips b{display:block}.chips small{color:#6B7890;font-size:12px}.cap{text-align:center;margin-top:12px}
.wrap{max-width:1040px;margin:0 auto;padding-left:20px;padding-right:20px}
header{position:sticky;top:0;z-index:9;background:#fffffff0;border-bottom:1px solid #EAEFF7}
.bar{display:flex;align-items:center;gap:14px;height:64px}.logo{font-weight:800;font-size:19px;margin-right:auto;white-space:nowrap}
nav{display:flex;gap:26px;margin-right:auto;font-weight:600;font-size:15px;color:#4A5874}
header button{border:0;background:none;color:#6B7890;font:inherit;font-size:14px;cursor:pointer}
.cta{background:#2F6BFF;color:#fff;border-radius:99px;padding:7px 18px;font-weight:700;font-size:14px;white-space:nowrap}
.hero{display:grid;grid-template-columns:1.2fr .8fr;gap:30px;align-items:center;padding-top:72px;padding-bottom:72px}
.tag{background:#EAF1FF;color:#2F6BFF;border-radius:99px;padding:6px 14px;font-weight:700;font-size:14px}
h1{font-size:clamp(34px,6vw,56px);line-height:1.22;letter-spacing:-.02em;margin:18px 0}.hero p,.lead,.split p{color:#6B7890}
.acts{display:flex;flex-wrap:wrap;gap:10px;margin-top:28px}.acts a{border-radius:14px;padding:14px 26px;font-weight:700}
.main{background:#2F6BFF;color:#fff}.sec{background:#F1F4FA}
.phone{justify-self:center;width:250px;padding:34px 14px 30px;border:9px solid #16213A;border-radius:42px;text-align:center;background:linear-gradient(#EAF1FF,#fff);box-shadow:0 30px 60px #2F6BFF2b}
.phone b,.phone small{display:block}.phone b{font-size:20px}.phone small{color:#6B7890}
.sw{width:88px;height:44px;border-radius:99px;background:#22C58B;margin:20px auto 0;position:relative}.sw:after{content:"";position:absolute;right:5px;top:5px;width:34px;height:34px;border-radius:50%;background:#fff}
.pet{position:relative;width:200px;height:180px;margin:0 auto}.pet svg{position:absolute;left:25px;top:15px;width:150px;height:150px}
.ring{position:absolute;left:15px;top:5px;width:170px;height:170px;border:2px solid #2F6BFF;border-radius:50%;opacity:0;animation:ping 3s ease-out infinite}.ring+.ring{animation-delay:1.5s}
@keyframes ping{0%{transform:scale(.6);opacity:.5}100%{transform:scale(1.15);opacity:0}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;scroll-behavior:auto!important}}
section{padding-top:56px;padding-bottom:56px;scroll-margin-top:64px}
h2{font-size:28px;text-align:center;letter-spacing:-.01em}.lead{text-align:center;margin-top:6px}
.plans{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:32px}
.plan{position:relative;display:flex;flex-direction:column;border:1px solid #E3E9F4;border-radius:22px;padding:26px 20px;text-align:center}
.plan.hot{border:2px solid #2F6BFF;box-shadow:0 16px 36px #2F6BFF24}
.plan em{position:absolute;top:-12px;left:50%;transform:translateX(-50%);background:#16213A;color:#fff;border-radius:99px;padding:2px 12px;font-style:normal;font-size:12px;white-space:nowrap}
.plan strong{font-size:30px;margin:10px 0 0}.plan p{color:#6B7890;font-size:14px;margin-bottom:18px}
.plan a{margin-top:auto;background:#F1F4FA;border-radius:12px;padding:11px;font-weight:700}.plan.hot a{background:#2F6BFF;color:#fff}
.band{background:#F5F8FF}.split{display:grid;grid-template-columns:1fr 1fr;gap:36px;align-items:start}.band .split{align-items:center}.band h2{text-align:left}
input,select,form button{width:100%;margin-top:10px;padding:14px 16px;border-radius:13px;border:1px solid #DCE3F0;background:#fff;color:#16213A;font:inherit}
input:focus,select:focus{outline:2px solid #2F6BFF}form button{background:#2F6BFF;border:0;color:#fff;font-weight:700;cursor:pointer}
.dls{display:flex;gap:14px;max-width:560px;margin:24px auto 0}.dl{flex:1;border:1px solid #E3E9F4;border-radius:18px;padding:18px;text-align:center}.dl b{display:block;font-size:18px}.dl small{color:#6B7890}.off{opacity:.5}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:14px}.steps>div{text-align:center;padding:14px 6px}.steps i{display:block;width:34px;height:34px;line-height:34px;margin:0 auto 8px;border-radius:50%;background:#2F6BFF;color:#fff;font-style:normal;font-weight:800}
.refund{max-width:560px;margin:24px auto 0;border:1px solid #E3E9F4;border-radius:22px;padding:6px 20px}.refund p{display:flex;justify-content:space-between;gap:12px;padding:14px 0}.refund p+p{border-top:1px solid #EAEFF7}.refund span{color:#2F6BFF;font-weight:700;text-align:right}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:28px}.cards>div{background:#F7F9FD;border-radius:22px;padding:26px}.cards i{font-style:normal;font-size:28px}.cards b{display:block;margin-top:8px}.cards p{color:#6B7890;font-size:14px}
.servers{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:24px}.servers li{display:flex;gap:12px;align-items:center;border:1px solid #E3E9F4;border-radius:16px;padding:14px 16px}.servers i{font-style:normal;font-size:28px}.servers small{display:block;color:#6B7890}
h3{font-size:20px;padding-bottom:12px;border-bottom:2px solid #16213A}
.notices li{display:flex;justify-content:space-between;gap:12px;padding:14px 2px;border-bottom:1px solid #EAEFF7}.notices time{color:#97A3BA;font-size:14px}
details{border-bottom:1px solid #EAEFF7;padding:14px 2px}summary{cursor:pointer;font-weight:600}details p{margin-top:8px}
.ok,.err{max-width:560px;margin:20px auto 0;padding:14px 18px;border-radius:14px;text-align:center}.ok{background:#E3F8EE;color:#0E6B45}.err{background:#FDECEE;color:#B0243A}
footer{background:#16213A;color:#AAB6D0;font-size:13px;padding:32px 0}footer b{color:#fff;font-size:15px}
@media(max-width:820px){nav{display:none}.hero,.split{grid-template-columns:1fr}.hero{text-align:center;padding-top:44px}.acts{justify-content:center}.plans,.servers,.cards{grid-template-columns:1fr 1fr}.band h2,.band p{text-align:center}}
@media(max-width:420px){.cards>div{padding:18px 14px}.plan{padding:24px 10px}.plan strong{font-size:24px}.bar{gap:10px}}
"""

def get_page(notice="", status=200):
    info = releases()
    def L(en, ko, zh=None): return f"<span class=en>{en}</span><span class=ko>{ko}</span><span class=zh>{zh or SITE_ZH.get(en, en)}</span><span class=ja>{SITE_JA.get(en, en)}</span><span class=ru>{SITE_RU.get(en, en)}</span>"
    def button(kind, label):
        v = info.get(kind)
        if not v: return f"<span class='dl off'><b>{label}</b><small>{L('Coming soon', '준비 중')}</small></span>"
        return f"<a class=dl href=/download/{FILES[kind][0]}><b>{label}</b><small>v{v['version']} · {v['size'] // 1_000_000} MB</small></a>"
    places = "".join(f"<span>{f} {L(en, ko)}</span>" for f, en, ko in [("🇯🇵", "Japan", "일본"), ("🇸🇬", "Singapore", "싱가포르"), ("🇺🇸", "USA", "미국"), ("🇮🇪", "Ireland", "아일랜드")])
    cards = "".join(f"<div><i>{icon}</i><b>{L(a, b)}</b><p>{L(c, d)}</p></div>" for icon, a, b, c, d in [
        ("👆", "One button", "버튼 하나면 끝", "No settings to learn.", "설정을 몰라도 돼요."),
        ("🔀", "Another way when blocked", "막히면 다른 길로", "Over 10 connection methods, switched automatically.", "10가지가 넘는 연결 방식을 자동으로 바꿔요."),
        ("💳", "No auto-billing", "자동 결제 없음", "You pay only when you choose to.", "원할 때만 직접 결제해요."),
        ("🔎", "Leak check", "유출 확인", "See if your email is in known leaks.", "내 이메일이 유출됐는지 앱에서 확인해요.")])
    steps = "".join(f"<div><i>{n}</i><b>{L(a, b)}</b></div>" for n, a, b in [("1", "Make an ID", "아이디 만들기"), ("2", "Get the app", "앱 받기"), ("3", "Press the cloud", "구름이 누르기")])
    servers = "".join(f"<li><i>{f}</i><b>{L(en, ko)}</b><small>{L(c, d)}</small></li>" for f, en, ko, c, d in [
        ("🇯🇵", "Japan", "일본", "Tokyo", "도쿄"), ("🇸🇬", "Singapore", "싱가포르", "Singapore", "싱가포르"),
        ("🇺🇸", "USA", "미국", "Oregon", "오리건"), ("🇮🇪", "Ireland", "아일랜드", "Dublin", "더블린")])
    cid, picture = verify.captcha() if CAPTCHA else ("", "")
    robot = f'<div class=cap>{picture}</div><input type=hidden name=cid value={cid}><input name=answer inputmode=numeric maxlength=5 aria-label=captcha placeholder="12345" required autocomplete=off><small>{L("Enter the numbers", "그림의 숫자 5개를 입력하세요", "请输入图中的数字")}</small>' if CAPTCHA else ""
    mail = f'<input name=email type=email aria-label=Email placeholder=Email maxlength=120 autocomplete=email><small>{L("Optional: only to recover your account", "선택 사항: 계정 복구에만 써요", "选填：仅用于找回账号")}</small>' if verify.mail_on() else ""
    def plan(en, ko, price_en, price_ko, note_en, note_ko, href, act_en, act_ko, badge="", hot=""):
        tag = f"<em>{badge}</em>" if badge else ""
        return f"<div class='plan {hot}'>{tag}<b>{L(en, ko)}</b><strong>{L(price_en, price_ko)}</strong><p>{L(note_en, note_ko)}</p><a href={href}>{L(act_en, act_ko)}</a></div>"
    plans = (plan("Free trial", "무료 체험", "$0", "0원", "7 days · 1 device · 20GB", "7일 · 기기 1대 · 20GB", "#signup", "Start", "시작하기")
        + plan("1 month", "1개월", "From $3", "4,000원부터", "50GB a month", "월 50GB 기준", "/pay", "Pay", "결제하기")
        + plan("6 months", "6개월", "From $12", "17,500원부터", "50GB a month", "월 50GB 기준", "/pay", "Pay", "결제하기", L("27% off", "27% 할인"))
        + plan("1 year", "1년", "From $21", "30,000원부터", "50GB a month", "월 50GB 기준", "/pay", "Pay", "결제하기", L("37% off", "37% 할인"), "hot"))
    notices = "".join(f"<li><span>{L(a, b)}</span><time>{d}</time></li>" for a, b, d in [
        ("Works on China Mobile (tester confirmed)", "중국 차이나 모바일에서 연결 확인", "2027.01.02"),
        ("Bluepine is in testing", "블루파인은 시험 운영 중이에요", "2026.12.24"),
        ("7-day free trial is open", "7일 무료 체험을 시작했어요", "2026.12.24")])
    faq = "".join(f"<details><summary>{L(a, b)}</summary><p>{L(c, d)}</p></details>" for a, b, c, d in [
        ("How many devices can I use?", "기기는 몇 대까지 되나요?", "One by default. Paid users can add up to 4 more, $2 per device per month.", "기본 1대예요. 유료 이용 중에는 최대 4대까지 추가할 수 있어요 (1대당 월 3,000원)."),
        ("Does it work in China?", "중국에서 되나요?", "A test user confirmed it connects on China Mobile, both with the app and a subscription link (2 January 2027). Other networks and dates may differ, so try the free trial first and keep a backup.", "중국 차이나 모바일에서 앱과 구독 링크 모두 연결되는 것을 테스터가 확인했어요 (2027-01-02). 통신망과 시기에 따라 다를 수 있으니 7일 무료 체험으로 먼저 확인하고 다른 연락 수단도 준비해 주세요."),
        ("Is there an iPhone app?", "아이폰 앱이 있나요?", "Not yet. Android and Windows only.", "아직 없어요. 안드로이드와 윈도우만 있어요."),
        ("The install is blocked on my phone.", "폰에서 설치가 막혀요.", "Android may warn about apps from outside the Play Store. Check the message before you choose to continue.", "플레이 스토어 밖의 앱은 안드로이드가 경고할 수 있어요. 안내를 확인한 뒤 진행해 주세요.")])
    return HTMLResponse(f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Bluepine VPN</title><style>{SITE_CSS}</style>
<header><div class="wrap bar"><a class=logo href=#top>🌲 Bluepine</a><nav><a href=#download>{L("Download", "다운로드")}</a><a href=#why>{L("Why", "왜 블루파인")}</a><a href=#price>{L("Pricing", "요금")}</a><a href=#refund>{L("Refunds", "환불")}</a><a href=#help>{L("Support", "고객센터")}</a><a href=https://net.delistapp.com/>DelistNet</a><a href=/login>{L("My account", "내 계정")}</a></nav><a href=/login style=font-size:14px;font-weight:700;white-space:nowrap>{L("Log in", "로그인")}</a><select id=lang aria-label=Language><option value=en>English</option><option value=ko>한국어</option><option value=zh>中文</option></select><a class=cta href=#signup>{L("Sign up", "회원가입")}</a></div></header>
<main id=top>{notice}
<section class="wrap hero"><div><span class=tag>{L("7 days free", "7일 무료 체험")}</span><h1>{L("Connect with<br><u>one button</u>", "버튼 하나로<br><u>간편하게 연결</u>")}</h1>
<p>{L("A simple VPN for Android and Windows. No auto-billing.", "안드로이드와 윈도우에서 쓰는 VPN. 자동 결제가 없어요.")}</p>
<div class=acts><a class=main href=#signup>{L("Start free", "무료로 시작하기")}</a><a class=sec href=#sublink>{L("Use a subscription link", "구독 링크로 쓰기", "使用订阅链接")}</a></div></div>
{GLOBE}</section>
<section class=wrap id=servers><h2>{L("Server locations", "서버 위치")}</h2><ul class=chips>{servers}</ul></section>
<section class=wrap id=sublink><h2>{L("Subscription link (recommended)", "구독 링크 (추천)", "订阅链接（推荐）")}</h2><p class=lead>{L("Cheaper, without the Bluepine app. Choose your data (10-1000GB) and 1-5 devices. Includes a speed-first profile and AmneziaWG files.", "Bluepine 앱 없이 더 싸게 써요. 데이터(10~1000GB)와 기기(1~5대)를 직접 고르고, 속도 우선 연결과 AmneziaWG 설정 파일도 드려요.", "不含 Bluepine 应用，价格更低。自选流量（10~1000GB）和设备数（1~5台），并提供速度优先线路和 AmneziaWG 配置文件。")}</p><p style=text-align:center><b>{L(f"From ${usd_price(1, 0, 50, 0, 1)} / month (50GB)", f"월 {link_price(1, 50, 1):,}원부터 (50GB)", f"每月 {yuan(link_price(1, 50, 1) + ZH_EXTRA)} 起（50GB）")}</b></p><div class=refund><p><b>iPhone</b><span><a href=https://hiddify.com rel=noopener target=_blank>Hiddify</a> · V2Box</span></p><p><b>Android</b><span><a href="https://play.google.com/store/apps/details?id=app.hiddify.com" rel=noopener target=_blank>Hiddify</a> · <a href=https://github.com/2dust/v2rayNG/releases rel=noopener target=_blank>v2rayNG</a></span></p></div><p class=lead>{L("Install the app before travelling to China. It may not be available there.", "중국에 가기 전에 앱을 미리 설치하세요. 현지에서는 못 받을 수 있어요.", "请在前往中国大陆前安装应用，当地可能无法下载。")}</p><p style=text-align:center><a href="/pay?link=1" style="display:inline-block;background:#2F6BFF;color:#fff;border-radius:12px;padding:13px 40px;font-weight:700">{L("Pay", "결제하기", "付款")}</a></p></section>
<section class=wrap id=why><h2>{L("Why Bluepine?", "왜 블루파인?")}</h2><div class=cards>{cards}</div>
<div class=steps>{steps}</div></section>
<section class="wrap" id=price><h2>{L("Choose a plan", "이용권 선택")}</h2><p class=lead>{L("Pay by Korean bank transfer or USDT. Time is added after we confirm it.", "계좌이체나 USDT 코인으로 결제해요. 입금 확인 후 기간이 늘어나요.")}</p><div class=plans>{plans}</div><table style="width:100%;margin-top:18px;text-align:center;border-collapse:collapse"><tr><th>{L("Data / month", "월 데이터")}</th><th>{L("1 month", "1개월")}</th><th>{L("6 months", "6개월")}</th><th>{L("1 year", "1년")}</th></tr>{"".join(f"<tr><td style=padding:8px><b>{g}GB</b></td>" + "".join(f"<td>{L(f'${USD[g][m]}', f'{w:,}원', yuan(w + ZH_EXTRA))}</td>" for m, w in p.items()) + "</tr>" for g, p in PRICES.items())}</table></section>
<section class=wrap id=refund><h2>{L("Refunds", "환불 안내")}</h2><div class=refund><p><b>{L("Within 7 days of payment", "결제 후 7일 이내")}</b><span>{L("Full refund", "전액 환불")}</span></p><p><b>{L("After 7 days", "7일이 지나면")}</b><span>{L("Unused days refunded", "안 쓴 기간만큼 환불")}</span></p><p><b>{L("How", "신청 방법")}</b><span><a href=/login>{L("My account &gt; Payments", "내 계정 &gt; 결제 내역")}</a></span></p></div></section>
<section class=band id=signup><div class="wrap split"><div><h2>{L("Try it free for 7 days", "7일 무료로 써 보세요")}</h2><p>{L("Make an ID, download the app, and log in. No payment info needed.", "아이디를 만들고 앱을 받아 로그인하면 끝이에요. 결제 정보는 필요 없어요.")}</p></div>
<form method=post action=/signup><input name=name aria-label=ID placeholder="ID (3-20, A-Z 0-9)" pattern="[A-Za-z0-9_-]{{3,20}}" autocomplete=username required>
<input name=password type=password aria-label=Password placeholder="Password (8+)" minlength=8 maxlength=128 autocomplete=new-password required>
{mail}{robot}
<input type=hidden name=lang id=signlang><button>{L("Create account", "계정 만들기")}</button></form></div></section>
<section class=wrap id=download><h2>{L("Download", "다운로드")}</h2><p class=lead>{L("Android: allow installs from this source when asked. Windows: extract all files, then run Bluepine.exe.", '안드로이드는 "이 출처 허용"을 켜 주세요. 윈도우는 압축을 모두 풀고 Bluepine.exe를 실행하세요.')}</p>
<div class=dls>{button("apk", "Android")}{button("windows", "Windows")}</div></section>
<section class=wrap><h2>DelistNet</h2><p class=lead>{L("Free encrypted DNS app by delistapp. It does not change your IP address.", "delistapp의 무료 암호화 DNS 앱이에요. IP 주소는 바뀌지 않아요.")} <a href=https://net.delistapp.com/>net.delistapp.com</a></p></section>
<section class="wrap split" id=help><div><h3>{L("Notices", "공지사항")}</h3><ul class=notices>{notices}</ul></div><div><h3>{L("Questions", "자주 묻는 질문")}</h3>{faq}</div></section>
</main>
<footer><div class=wrap><b>🌲 Bluepine VPN</b><p>{L("Test version, may not connect on every network. Some countries restrict VPN use; check local law first.", "시험 버전이라 연결되지 않을 수 있어요. VPN을 제한하는 나라가 있으니 현지 법을 먼저 확인해 주세요.")}</p></div></footer>
<script>
var b=document.getElementById("lang"),order=["en","ko","zh"],cur;
function set(l){{cur=l;document.body.classList.toggle("kr",l=="ko");document.body.classList.toggle("cn",l=="zh");document.body.classList.toggle("jp",l=="ja");document.body.classList.toggle("rs",l=="ru");b.value=l;document.documentElement.lang=l=="zh"?"zh-CN":l;document.getElementById("signlang").value=l;document.cookie="lang="+l+";path=/;max-age=31536000;samesite=lax";try{{localStorage.lang=l}}catch(e){{}}}}
var saved;try{{saved=localStorage.lang}}catch(e){{}}
var m=location.search.match(/lang=(en|ko|zh)/);
set(m?m[1]:order.indexOf(saved)>=0?saved:({{ko:"ko",en:"en"}})[(navigator.language||"").slice(0,2)]||"zh");
b.onchange=function(){{set(b.value);}};
</script></html>""", status)

@app.on_event("startup")
def start():
    init()
    threading.Thread(target=expire_loop, daemon=True).start()
