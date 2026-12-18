"""联网检索工具：当课程知识库未收录某个主题时，实时抓取公开搜索结果供智能体学习。

实现要点：
- 同时请求必应中文（cn.bing.com）与 360 搜索（www.so.com）的 HTML 结果页；
- 解析每条结果的标题、摘要与链接，按与主题词的重合度重新排序（避免搜索引擎把长词拆错）；
- 任一引擎失败自动忽略，全部失败才抛出 ConnectionError，交由 Agent 的异常降级策略处理；
- 不依赖额外第三方解析库（仅 requests + 正则），返回结构与知识库片段保持可区分。
"""
import html
import re

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 主题词重合度计算时忽略的常见虚词二元组
_STOP = {"什么", "怎么", "如何", "中的", "以及", "一个", "我们", "可以", "介绍", "讲解",
         "学习", "复习", "一下", "帮我", "请问", "关于"}


def _clean(fragment: str) -> str:
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", fragment, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = s.replace("\u2002", " ").replace("\u2003", " ").replace("\xa0", " ")
    s = re.sub(r"^.*?(?:文章浏览|阅读)\s*阅读?\s*\d+(?:\.\d+)?[wW万kK]?\s*次[^。]*。", "", s)   # CSDN 等站点前缀噪声
    s = re.sub(r"^\d{4}年\d{1,2}月\d{1,2}日\s*[·\-—]\s*", "", s)
    s = s.replace("阅读更多", "").replace("…", "")
    return re.sub(r"\s+", " ", s).strip()


def _terms(text: str) -> set:
    text = (text or "").lower()
    toks = set(re.findall(r"[a-z0-9]{2,}", text))
    zh = re.sub(r"[^\u4e00-\u9fff]", "", text)
    toks |= {zh[i:i + 2] for i in range(len(zh) - 1)}
    return toks - _STOP


class WebSearch:
    """联网搜索：输入一个学习主题，返回若干条 {title, snippet, url, engine}。"""

    def __init__(self, timeout: float = 8.0):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})

    # ---- 搜索引擎解析 ----
    def _bing(self, query: str):
        r = self.session.get("https://cn.bing.com/search",
                             params={"q": query, "setlang": "zh-Hans", "mkt": "zh-CN"},
                             timeout=self.timeout)
        r.raise_for_status()
        out = []
        for b in re.findall(r'<li class="b_algo".*?</li>', r.text, re.S):
            tm = re.search(r"<h2[^>]*>(.*?)</h2>", b, re.S)
            um = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"', b, re.S)
            pm = re.search(r"<p[^>]*>(.*?)</p>", b, re.S)
            title = _clean(tm.group(1)) if tm else ""
            snippet = _clean(pm.group(1)) if pm else ""
            url = html.unescape(um.group(1)) if um else ""
            if title and snippet:
                out.append({"title": title, "snippet": snippet, "url": url, "engine": "bing"})
        return out

    def _so360(self, query: str):
        r = self.session.get("https://www.so.com/s", params={"q": query}, timeout=self.timeout)
        r.raise_for_status()
        out = []
        for it in re.findall(r'<li class="res-list[^"]*".*?</li>', r.text, re.S):
            tm = re.search(r"<h3[^>]*>(.*?)</h3>", it, re.S)
            sm = re.search(
                r'<(?:span|p|div)[^>]*class="[^"]*(?:res-list-summary|res-desc)[^"]*"[^>]*>(.*?)</(?:span|p|div)>',
                it, re.S)
            um = re.search(r'data-mdurl="([^"]+)"', it)
            title = _clean(tm.group(1)) if tm else ""
            snippet = _clean(sm.group(1)) if sm else ""
            url = html.unescape(um.group(1)) if um else ""
            if title and snippet:
                out.append({"title": title, "snippet": snippet, "url": url, "engine": "so360"})
        return out

    # ---- 排序与入口 ----
    @staticmethod
    def _rank(query: str, item: dict) -> float:
        q = _terms(query)
        if not q:
            return 0.0
        body = _terms(item["title"] + " " + item["snippet"])
        title = _terms(item["title"])
        cov = len(q & body) / len(q)
        tcov = len(q & title) / len(q)
        return cov + 0.8 * tcov

    def __call__(self, query: str, top_k: int = 5):
        query = re.sub(r"\s+", " ", (query or "")).strip()
        if not query:
            return []
        merged, errors = [], []
        for fn in (self._bing, self._so360):
            try:
                merged.extend(fn(query))
            except Exception as e:  # 单个引擎失败不影响整体
                errors.append(f"{fn.__name__}: {type(e).__name__}")
        # 按相关度过滤（剔除搜索引擎联想出的无关结果），再按 URL/标题去重
        q = _terms(query)
        seen, uniq = set(), []
        for it in sorted(merged, key=lambda x: self._rank(query, x), reverse=True):
            score = self._rank(query, it)
            if score < 0.35:
                continue
            # 摘要与主题毫无重合的（如字体加密的乱码文库页）丢弃
            if len(q) >= 3 and not (q & _terms(it["snippet"] + it["title"])):
                continue
            key = it["url"] or it["title"]
            if key in seen or it["title"] in seen:
                continue
            seen.add(key)
            seen.add(it["title"])
            uniq.append(it)
        if not uniq:
            if errors:
                raise ConnectionError("联网检索失败：" + "；".join(errors))
            return []
        return uniq[:top_k]
