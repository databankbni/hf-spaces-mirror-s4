"""
تحويل كل 'سيرفر' (بيانات خام من Firestore) إلى رابط مشاهدة فعلي.
نفس منطق resolveServerModel بالكود الأصلي (Kotlin) حرفياً، بايثون + httpx.

ملاحظة مهمة: أسماء السيرفرات (MF, ST, MG, KF, PD, VT, AR, WC, BU, QI) مأخوذة
من الكود الأصلي بدون معرفة مؤكدة لأي استضافة فيديو تقابل كل رمز فعلياً.
بعد أول اختبار حي راح نحتاج نتأكد التصنيفات صحيحة ونضيف أي رمز جديد يظهر.
"""
import re
from urllib.parse import urljoin

import httpx

from .firestore_client import get_server_words

OG_VIDEO_RE = re.compile(r'<meta property="og:video" content="([^"]+)"')
PD_HREF_RE = re.compile(r'href="(/u/[A-Za-z0-9_-]+)"[^>]*>\s*(?:Download|تحميل|download)', re.IGNORECASE)
PD_U_RE = re.compile(r"(/u/[A-Za-z0-9_-]+)")
PD_ABS_RE = re.compile(r"https?://pixeldrain\.com/u/[A-Za-z0-9_-]+")


async def resolve_server(client: httpx.AsyncClient, server: dict) -> str | None:
    raw_name = server.get("name") or ""
    name = raw_name.upper()
    link = server.get("link")
    if not link:
        return None

    try:
        # روابط مباشرة تُستخدم كما هي
        if name in ("MF", "ST", "MG"):
            return link

        if name == "KF":
            words = await get_server_words(client, raw_name)
            if not words.get("word1") or not words.get("word2"):
                return None
            res = await client.get(link)
            text = res.text
            extracted = text.split(words["word1"], 1)[-1].split(words["word2"], 1)[0]
            return f"https://{extracted.replace('amp;', '')}"

        if name == "PD":
            res = await client.get(link)
            html = res.text
            m = OG_VIDEO_RE.search(html)
            if m:
                return m.group(1).replace("&amp;", "&")
            m2 = PD_HREF_RE.search(html)
            if m2:
                return urljoin(link, m2.group(1))
            m3 = PD_U_RE.search(html)
            if m3:
                return urljoin(link, m3.group(1))
            m4 = PD_ABS_RE.search(html)
            if m4:
                return m4.group(0)
            return link

        if name == "VT":
            words = await get_server_words(client, raw_name)
            if not all(words.get(k) for k in ("word1", "word2", "word3", "word4")):
                return None
            res1 = await client.get(link)
            part1 = (
                res1.text.split(words["word1"], 1)[-1]
                .split(words["word2"], 1)[0]
                .replace('">', "")
                .strip()
            )
            new_link = f"https://vidtube.one{part1}"
            res2 = await client.get(new_link)
            tail = res2.text.split(words["word3"], 1)[-1].split(words["word4"], 1)[0]
            return f"https://{tail}"

        if name == "AR":
            res = await client.get(link, follow_redirects=True)
            return str(res.url)

        if name == "WC":
            res = await client.get(link, follow_redirects=False)
            return res.headers.get("location")

        if name == "BU":
            return None

        if name == "QI":
            return server.get("original_link") or link

        # نوع غير معروف: نفس المنطق الافتراضي بالكود الأصلي
        words = await get_server_words(client, raw_name)
        if not words.get("word1") or not words.get("word2"):
            return None
        res = await client.get(link)
        text = res.text
        return text.split(words["word1"], 1)[-1].split(words["word2"], 1)[0].replace("amp;", "")

    except Exception:
        return None
