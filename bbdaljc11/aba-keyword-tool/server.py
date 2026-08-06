# -*- coding: utf-8 -*-
"""
ABA关键词分析工具 - HTTP服务器
支持自动检测新数据文件并更新
新增：趋势关键词排行榜
"""
import json
import os
import csv
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from pathlib import Path
import threading
import time

# 配置
DATA_ROOT = r"D:\工作\39\关键词整理\ABA排名"
DATA_FILE = os.path.join(os.path.dirname(__file__), 'keywords_data.json')
META_FILE = os.path.join(os.path.dirname(__file__), 'data_meta.json')

keywords_data = {}
trends_cache = None
trends_cache_time = 0
data_lock = threading.Lock()

def get_csv_files():
    """获取所有CSV文件及其修改时间"""
    files = {}
    for year_dir in Path(DATA_ROOT).glob('*年'):
        if year_dir.is_dir():
            for csv_file in year_dir.glob('*.csv'):
                files[csv_file.name] = csv_file.stat().st_mtime
    return files

def load_meta():
    """加载元数据"""
    if os.path.exists(META_FILE):
        with open(META_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'files': {}}

def save_meta(meta):
    """保存元数据"""
    with open(META_FILE, 'w', encoding='utf-8') as f:
        json.dump(meta, f)

def parse_csv(filepath):
    """解析单个CSV文件"""
    result = {}
    with open(filepath, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        next(reader)  # 跳过元数据
        headers = next(reader)
        
        rank_idx = keyword_idx = None
        for i, h in enumerate(headers):
            if h == '搜索频率排名':
                rank_idx = i
            elif h == '搜索词':
                keyword_idx = i
        
        if rank_idx is None or keyword_idx is None:
            return result
        
        for row in reader:
            if len(row) <= max(rank_idx, keyword_idx):
                continue
            try:
                keyword = row[keyword_idx].strip().lower()
                rank = int(row[rank_idx])
                if keyword:
                    result[keyword] = rank
            except (ValueError, IndexError):
                continue
    return result

def update_data(progress_callback=None):
    """更新数据（增量更新）"""
    global keywords_data, trends_cache
    
    current_files = get_csv_files()
    meta = load_meta()
    stored_files = meta.get('files', {})
    
    # 检查是否有新文件或修改过的文件
    need_update = False
    for fname, mtime in current_files.items():
        if fname not in stored_files or stored_files[fname] < mtime:
            need_update = True
            break
    
    if not need_update and os.path.exists(DATA_FILE):
        # 没有新文件，直接加载现有数据
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            keywords_data = json.load(f)
        trends_cache = None  # 清除缓存
        return False, f"数据已是最新，共 {len(keywords_data)} 个关键词"
    
    # 有新文件，需要更新
    from collections import defaultdict
    all_data = defaultdict(dict)
    
    years = sorted([d.name for d in Path(DATA_ROOT).glob('*年') if d.is_dir()])
    total_files = len(current_files)
    processed = 0
    
    for year in years:
        year_path = Path(DATA_ROOT) / year
        csv_files = sorted(year_path.glob('*.csv'))
        
        for csv_file in csv_files:
            month_key = csv_file.stem
            data = parse_csv(csv_file)
            for keyword, rank in data.items():
                all_data[keyword][month_key] = rank
            
            processed += 1
            if progress_callback:
                progress_callback(processed, total_files, csv_file.name)
    
    # 保存数据
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False)
    
    # 更新元数据
    meta['files'] = current_files
    meta['last_update'] = time.strftime('%Y-%m-%d %H:%M:%S')
    save_meta(meta)
    
    with data_lock:
        keywords_data = all_data
        trends_cache = None  # 清除缓存
    
    return True, f"数据已更新，共 {len(all_data)} 个关键词"

def load_data():
    """启动时加载数据"""
    global keywords_data
    print("正在检查数据更新...")
    updated, msg = update_data()
    print(msg)

def calculate_trends():
    """
    计算趋势关键词排行榜
    逻辑：同比增长（最新月 vs 去年同期），排名提升幅度大的为趋势词
    返回所有符合条件的趋势词（前端筛选排序）
    """
    global trends_cache, trends_cache_time
    
    # 缓存5分钟
    if trends_cache and time.time() - trends_cache_time < 300:
        return trends_cache
    
    with data_lock:
        if not keywords_data:
            return []
        
        # 找出最新的月份和去年同期
        all_months = set()
        for kw_data in keywords_data.values():
            all_months.update(kw_data.keys())
        
        all_months = sorted(all_months)
        if len(all_months) < 2:
            return []
        
        latest_month = all_months[-1]  # 最新月份，如 202603
        latest_year = int(latest_month[:4])
        latest_mon = int(latest_month[4:])
        
        # 去年同期
        yoy_month = f"{latest_year - 1}{latest_month[4:]}"  # 如 202503
        
        # 如果去年同期数据不存在，找最近的可用月份
        if yoy_month not in all_months:
            # 找一个年份更早的同一月份
            for y in range(latest_year - 1, 2019, -1):
                check_month = f"{y}{latest_month[4:]}"
                if check_month in all_months:
                    yoy_month = check_month
                    break
        
        if yoy_month not in all_months:
            return []
        
        trends = []
        
        for keyword, data in keywords_data.items():
            if latest_month in data and yoy_month in data:
                current_rank = data[latest_month]
                prev_rank = data[yoy_month]
                
                # 只考虑排名在前50000的关键词（有一定搜索量）
                if current_rank > 50000:
                    continue
                
                # 排名提升（数值减小为提升）
                rank_improve = prev_rank - current_rank
                
                # 只考虑排名提升的关键词
                if rank_improve <= 0:
                    continue
                
                # 提升百分比
                improve_pct = rank_improve / prev_rank * 100
                
                # 综合评分：提升幅度 + 当前排名权重
                # 排名越靠前，权重越高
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
        
        # 按评分排序，返回所有（前端筛选）
        trends.sort(key=lambda x: x['score'], reverse=True)
        
        trends_cache = trends
        trends_cache_time = time.time()
        
        return trends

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
        elif parsed.path == '/api/update':
            self.handle_update()
        elif parsed.path == '/api/trends':
            self.handle_trends()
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
        """返回数据状态"""
        meta = load_meta()
        with data_lock:
            self.send_json({
                'keywords_count': len(keywords_data),
                'files_count': len(meta.get('files', {})),
                'last_update': meta.get('last_update', '未知')
            })
    
    def handle_update(self):
        """手动触发数据更新"""
        def do_update():
            updated, msg = update_data()
            print(f"数据更新完成: {msg}")
        
        # 异步更新
        threading.Thread(target=do_update, daemon=True).start()
        self.send_json({'message': '数据更新已开始，请稍后刷新页面'})
    
    def handle_trends(self):
        """返回趋势关键词排行榜"""
        try:
            trends = calculate_trends()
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
    
    def send_json(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))
    
    def log_message(self, format, *args):
        # 简化日志输出
        if '/api/' in args[0]:
            print(f"[API] {args[0]}")

def run(port=8765):
    load_data()
    server = HTTPServer(('0.0.0.0', port), ABAServer)
    print(f"\n服务器运行中: http://127.0.0.1:{port}")
    # 获取局域网IP
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
        s.close()
        print(f"局域网访问: http://{local_ip}:{port}")
    except:
        pass
    print("按 Ctrl+C 停止\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")

if __name__ == '__main__':
    run()
