"""가입 확인: 그림 숫자(자동 가입 방지)와 이메일 인증 번호."""
import os, random, secrets, smtplib, ssl, time
from email.message import EmailMessage

captchas = {}  # 번호표 -> (정답, 만료). 한 번만 쓴다
# 7칸 숫자: 위, 오른위, 오른아래, 아래, 왼아래, 왼위, 가운데
SEG = [((0, 0), (1, 0)), ((1, 0), (1, 1)), ((1, 1), (1, 2)), ((0, 2), (1, 2)), ((0, 1), (0, 2)), ((0, 0), (0, 1)), ((0, 1), (1, 1))]
DIGITS = ["012345", "12", "01346", "01236", "1256", "02356", "023456", "012", "0123456", "012356"]

def captcha():
    """(번호표, SVG 그림). 숫자는 글자가 아니라 흔든 선으로 그린다."""
    now = time.time()
    for k in [k for k, v in captchas.items() if v[1] < now]: captchas.pop(k, None)
    while len(captchas) >= 5000: captchas.pop(next(iter(captchas)))
    rng = random.SystemRandom()
    answer = "".join(rng.choice("0123456789") for _ in range(5))
    j = lambda: rng.uniform(-2.5, 2.5)
    lines = []
    for i, d in enumerate(answer):
        x, y, tilt = 18 + i * 36 + j(), 12 + j(), rng.uniform(-5, 5)
        for s in DIGITS[int(d)]:
            (a, b), (c, e) = SEG[int(s)]
            lines.append(f"M{x + a * 18 + (2 - b) * tilt / 2 + j():.1f} {y + b * 18 + j():.1f}L{x + c * 18 + (2 - e) * tilt / 2 + j():.1f} {y + e * 18 + j():.1f}")
    noise = "".join(f"M{rng.uniform(0, 200):.0f} {rng.uniform(0, 60):.0f}q{rng.uniform(-30, 30):.0f} {rng.uniform(-20, 20):.0f} {rng.uniform(-50, 50):.0f} {rng.uniform(-20, 20):.0f}" for _ in range(6))
    rng.shuffle(lines)
    key = secrets.token_urlsafe(12)
    captchas[key] = (answer, now + 600)
    svg = f"<svg viewBox='0 0 200 60' width=200 height=60 role=img aria-label=captcha style='background:#F1F4FA;border-radius:12px'><path d='{noise}' stroke='#9DB4E8' stroke-width='1.5' fill='none'/><path d='{''.join(lines)}' stroke='#16213A' stroke-width='3.5' stroke-linecap='round' fill='none'/></svg>"
    return key, svg

def captcha_ok(key, answer):
    item = captchas.pop(key, None)
    return bool(item) and item[1] > time.time() and secrets.compare_digest(item[0].encode(), answer.strip().encode())

def mail_on():
    return all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"))

def send_code(to, code):
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = f"Bluepine 인증 번호 {code}", os.environ["SMTP_USER"], to
    m.set_content(f"인증 번호 / Verification code: {code}\n\n10분 안에 입력해 주세요. 가입한 적이 없다면 무시하세요.\nEnter it within 10 minutes. If you did not sign up, ignore this mail.")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=20) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        s.send_message(m)
