# -*- coding: utf-8 -*-
"""
ABA关键词分析工具 - Hugging Face Spaces 版本
支持：关键词搜索、趋势排行榜（自选对比时间区间）
"""
import json
import os
import csv
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, urlparse
from pathlib import Path
import threading
import time

# 配置
DATA_FILE = os.path.join(os.path.dirname(__file__), 'keywords_data.json')

keywords_data = {}
trends_cache = None
trends_cache_time = 0
data_lock = threading.Lock()


def load_data():
    global keywords_data
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            keywords_data = json.load(f)
        print(f"已加载 {len(keywords_data)} 个关键词")
    else:
        print("警告: keywords_data.json 不存在")


def _get_all_months_unlocked():
    """获取所有可用月份列表（不加锁，调用方需持有data_lock）"""
    months = set()
    for kw_data in keywords_data.values():
        months.update(kw_data.keys())
    return sorted(months)


def get_all_months():
    """获取所有可用月份列表"""
    with data_lock:
        return _get_all_months_unlocked()


def calculate_trends(from_month=None, to_month=None):
    """
    计算趋势关键词排行榜
    from_month: 基准期（旧月份），默认自动选去年同期
    to_month: 对比期（新月份），默认自动选最新月
    """
    global trends_cache, trends_cache_time

    custom_range = from_month is not None or to_month is not None

    if not custom_range and trends_cache and time.time() - trends_cache_time < 300:
        return trends_cache

    with data_lock:
        if not keywords_data:
            return []

        all_months = _get_all_months_unlocked()
        if len(all_months) < 2:
            return []

        # 确定对比期（to_month）
        if to_month and to_month in all_months:
            latest_month = to_month
        else:
            latest_month = all_months[-1]

        # 确定基准期（from_month）
        if from_month and from_month in all_months:
            yoy_month = from_month
        else:
            latest_year = int(latest_month[:4])
            yoy_month = f"{latest_year - 1}{latest_month[4:]}"
            if yoy_month not in all_months:
                for y in range(latest_year - 1, 2019, -1):
                    check_month = f"{y}{latest_month[4:]}"
                    if check_month in all_months:
                        yoy_month = check_month
                        break

        if yoy_month not in all_months or yoy_month == latest_month:
            return []

        kw_snapshot = keywords_data

    try:
        import numpy as np
        return _calculate_trends_numpy(kw_snapshot, latest_month, yoy_month, custom_range)
    except ImportError:
        return _calculate_trends_pure(kw_snapshot, latest_month, yoy_month, custom_range)


def _calculate_trends_numpy(kw_data, latest_month, yoy_month, custom_range):
    """numpy加速版"""
    global trends_cache, trends_cache_time
    import numpy as np

    keywords = []
    current_ranks = []
    prev_ranks = []

    for keyword, data in kw_data.items():
        if latest_month in data and yoy_month in data:
            cr = data[latest_month]
            pr = data[yoy_month]
            if cr <= 50000:
                keywords.append(keyword)
                current_ranks.append(cr)
                prev_ranks.append(pr)

    if not keywords:
        return []

    cr = np.array(current_ranks, dtype=np.float64)
    pr = np.array(prev_ranks, dtype=np.float64)
    rank_improve = pr - cr

    mask = rank_improve > 0
    keywords = [k for k, m in zip(keywords, mask) if m]
    cr = cr[mask]
    pr = pr[mask]
    rank_improve = rank_improve[mask]

    if len(cr) == 0:
        return []

    improve_pct = (rank_improve / pr * 100)
    rank_weight = np.maximum(0.1, 1 - cr / 50000)
    score = improve_pct * rank_weight

    order = np.argsort(-score)[:1000]

    trends = []
    for idx in order:
        trends.append({
            'keyword': keywords[idx],
            'current_rank': int(cr[idx]),
            'prev_rank': int(pr[idx]),
            'rank_improve': int(rank_improve[idx]),
            'improve_pct': round(float(improve_pct[idx]), 1),
            'score': round(float(score[idx]), 2),
            'latest_month': latest_month,
            'yoy_month': yoy_month
        })

    if not custom_range:
        trends_cache = trends
        trends_cache_time = time.time()

    return trends


def _calculate_trends_pure(kw_data, latest_month, yoy_month, custom_range):
    """纯Python回退版"""
    global trends_cache, trends_cache_time

    trends = []
    for keyword, data in kw_data.items():
        if latest_month in data and yoy_month in data:
            current_rank = data[latest_month]
            prev_rank = data[yoy_month]
            if current_rank > 50000:
                continue
            rank_improve = prev_rank - current_rank
            if rank_improve <= 0:
                continue
            improve_pct = rank_improve / prev_rank * 100
            rank_weight = max(0.1, 1 - current_rank / 50000)
            score = improve_pct * rank_weight
            trends.append({
                'keyword': keyword,
                'current_rank': current_rank,
                'prev_rank': prev_rank,
                'rank_improve': rank_improve,
                'improve_pct': round(improve_pct, 1),
                'score': round(score, 2),
                'latest_month': latest_month,
                'yoy_month': yoy_month
            })

    trends.sort(key=lambda x: x['score'], reverse=True)
    trends = trends[:1000]

    if not custom_range:
        trends_cache = trends
        trends_cache_time = time.time()

    return trends


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class ABAServer(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.dirname(__file__), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == '/api/search':
            self.handle_search(parsed.query)
        elif parsed.path == '/api/suggest':
            self.handle_suggest(parsed.query)
        elif parsed.path == '/api/status':
            self.handle_status()
        elif parsed.path == '/api/trends':
            self.handle_trends(parsed.query)
        elif parsed.path == '/api/months':
            self.handle_months()
        else:
            super().do_GET()

    def handle_search(self, query_string):
        params = parse_qs(query_string)
        keyword = params.get('q', [''])[0].strip().lower()

        if not keyword:
            self.send_json({'error': '请输入关键词'})
            return

        with data_lock:
            if keyword in keywords_data:
                data = keywords_data[keyword]
                sorted_months = sorted(data.keys())
                ranks = [data[m] for m in sorted_months]

                self.send_json({
                    'keyword': keyword,
                    'found': True,
                    'months': sorted_months,
                    'ranks': ranks
                })
            else:
                self.send_json({
                    'keyword': keyword,
                    'found': False,
                    'message': '未找到该关键词'
                })

    def handle_suggest(self, query_string):
        params = parse_qs(query_string)
        prefix = params.get('q', [''])[0].strip().lower()
        limit = int(params.get('limit', [10])[0])

        if not prefix:
            self.send_json({'suggestions': []})
            return

        with data_lock:
            matches = []
            for kw in keywords_data.keys():
                if kw.startswith(prefix):
                    matches.append(kw)
                    if len(matches) >= limit:
                        break

        self.send_json({'suggestions': matches})

    def handle_status(self):
        self.send_json({
            'keywords_count': len(keywords_data),
            'status': 'running'
        })

    def handle_trends(self, query_string):
        """返回趋势关键词排行榜，支持自选对比月份"""
        try:
            params = parse_qs(query_string)
            from_month = params.get('from', [None])[0]
            to_month = params.get('to', [None])[0]
            trends = calculate_trends(from_month=from_month, to_month=to_month)
            self.send_json({
                'success': True,
                'trends': trends,
                'total': len(trends)
            })
        except Exception as e:
            self.send_json({
                'success': False,
                'error': str(e)
            })

    def handle_months(self):
        """返回所有可用月份列表及关键词总数"""
        months = get_all_months()
        with data_lock:
            kw_count = len(keywords_data)
        self.send_json({
            'success': True,
            'months': months,
            'keyword_count': kw_count
        })

    def send_json(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def log_message(self, format, *args):
        if '/api/' in args[0]:
            print(f"[API] {args[0]}")


def run(port=7860):
    load_data()
    port = int(os.environ.get('PORT', port))
    server = ThreadedHTTPServer(('0.0.0.0', port), ABAServer)
    print(f"\n服务器运行中: http://0.0.0.0:{port}")
    server.serve_forever()


if __name__ == '__main__':
    run()
