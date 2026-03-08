#!/usr/bin/env python3
"""
视频解析工具 - 在线视频解析服务
支持解析多个主流视频平台的真实下载地址
"""

import re
import json
import requests
import hashlib
from urllib.parse import urlparse, parse_qs, unquote
from flask import Flask, render_template, request, jsonify, Response
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# 用户代理列表
USER_AGENTS = {
    'pc': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'mobile': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
    'spider': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'
}


class VideoParser:
    """视频解析器基类"""
    
    def __init__(self, url, user_agent='pc', fake_ip=None):
        self.url = url
        self.user_agent = USER_AGENTS.get(user_agent, USER_AGENTS['pc'])
        self.fake_ip = fake_ip
        self.session = requests.Session()
        self.headers = {
            'User-Agent': self.user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        if fake_ip:
            self.headers['X-Forwarded-For'] = fake_ip
            self.headers['X-Real-IP'] = fake_ip
    
    def parse(self):
        """解析视频 - 子类需要重写此方法"""
        raise NotImplementedError


class BilibiliParser(VideoParser):
    """B站视频解析器 - 支持获取真实视频地址"""
    
    def parse(self):
        try:
            # 提取BV号或av号
            bvid_match = re.search(r'BV\w+', self.url)
            avid_match = re.search(r'av(\d+)', self.url)
            
            bvid = None
            avid = None
            
            if bvid_match:
                bvid = bvid_match.group()
            elif avid_match:
                avid = avid_match.group(1)
            else:
                # 尝试短链接
                if 'b23.tv' in self.url:
                    resp = self.session.head(self.url, headers=self.headers, allow_redirects=True, timeout=10)
                    redirect_url = resp.url
                    bvid_match = re.search(r'BV\w+', redirect_url)
                    if bvid_match:
                        bvid = bvid_match.group()
                
            if not bvid and not avid:
                return {'error': '无法识别B站视频ID'}
            
            # 1. 获取视频基本信息
            if bvid:
                info_url = f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}'
            else:
                info_url = f'https://api.bilibili.com/x/web-interface/view?aid={avid}'
            
            resp = self.session.get(info_url, headers=self.headers, timeout=10)
            info_data = resp.json()
            
            if info_data.get('code') != 0:
                return {'error': f"获取视频信息失败: {info_data.get('message', '未知错误')}"}
            
            video_info = info_data['data']
            aid = video_info.get('aid')
            cid = video_info.get('cid')
            bvid = video_info.get('bvid')
            
            result = {
                'title': video_info.get('title', '未知标题'),
                'description': video_info.get('desc', ''),
                'thumbnail': video_info.get('pic', ''),
                'author': video_info.get('owner', {}).get('name', '未知作者'),
                'duration': video_info.get('duration', 0),
                'formats': []
            }
            
            # 2. 尝试获取视频下载地址
            video_urls = self._get_video_urls(aid, cid, bvid)
            
            if video_urls:
                result['formats'].extend(video_urls)
            else:
                # 如果获取不到直接地址，添加页面链接
                result['formats'].append({
                    'quality': '在线播放',
                    'url': self.url,
                    'type': 'web'
                })
            
            return result
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {'error': f'解析失败: {str(e)}'}
    
    def _get_video_urls(self, aid, cid, bvid):
        """获取B站视频真实地址 - 获取多清晰度"""
        formats = []
        found_urls = set()  # 去重
        referer = f'https://www.bilibili.com/video/{bvid}'
        
        # 方法1: 获取多清晰度视频 (最高优先级)
        try:
            headers = self.headers.copy()
            headers['Referer'] = referer
            
            # 清晰度映射
            quality_map = {
                127: '8K', 126: '杜比视界', 125: 'HDR', 120: '4K',
                116: '1080P60', 112: '1080P+', 80: '1080P',
                74: '720P60', 64: '720P', 32: '480P', 16: '360P'
            }
            
            # 先尝试获取高清晰度 (1080P+)
            api_url = f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=120&fnval=0&fourk=1'
            resp = self.session.get(api_url, headers=headers, timeout=10)
            data = resp.json()
            
            if data.get('code') == 0 and data.get('data'):
                data_obj = data['data']
                accept_quality = data_obj.get('accept_quality', [])
                
                # 获取每个清晰度的URL
                for qn in accept_quality[:4]:  # 最多前4个清晰度
                    try:
                        qn_api = f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn={qn}&fnval=0'
                        qn_resp = self.session.get(qn_api, headers=headers, timeout=10)
                        qn_data = qn_resp.json()
                        
                        if qn_data.get('code') == 0:
                            durl = qn_data['data'].get('durl', [])
                            if durl:
                                video_url = durl[0].get('url')
                                size = durl[0].get('size', 0)
                                
                                if video_url and video_url not in found_urls:
                                    found_urls.add(video_url)
                                    quality_name = quality_map.get(qn, f'清晰度{qn}')
                                    size_str = f' ({round(size/1024/1024, 1)}MB)' if size else ''
                                    
                                    formats.append({
                                        'quality': f'{quality_name}{size_str}',
                                        'url': video_url,
                                        'type': 'direct',
                                        'referer': referer  # 添加referer用于下载
                                    })
                    except:
                        continue
                        
        except Exception as e:
            pass
        
        # 方法2: 如果上面失败，使用备用方式
        if not formats:
            try:
                backup_qualities = [80, 64, 32, 16]
                headers = self.headers.copy()
                headers['Referer'] = referer
                
                for qn in backup_qualities:
                    try:
                        api_url = f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn={qn}&fnval=0'
                        resp = self.session.get(api_url, headers=headers, timeout=10)
                        data = resp.json()
                        
                        if data.get('code') == 0:
                            durl = data['data'].get('durl', [])
                            if durl:
                                video_url = durl[0].get('url')
                                size = durl[0].get('size', 0)
                                
                                if video_url and video_url not in found_urls:
                                    found_urls.add(video_url)
                                    quality_name = quality_map.get(qn, f'清晰度{qn}')
                                    size_str = f' ({round(size/1024/1024, 1)}MB)' if size else ''
                                    
                                    formats.append({
                                        'quality': f'{quality_name}{size_str}',
                                        'url': video_url,
                                        'type': 'direct',
                                        'referer': referer
                                    })
                    except:
                        continue
                        
            except Exception as e:
                pass
        
        # 方法3: 尝试解析HTML页面获取视频地址
        if not formats:
            try:
                video_page_url = f'https://www.bilibili.com/video/{bvid}'
                headers = self.headers.copy()
                headers['Referer'] = 'https://www.bilibili.com'
                
                resp = self.session.get(video_page_url, headers=headers, timeout=15)
                html = resp.text
                
                # 尝试从页面中提取__playinfo__
                playinfo_match = re.search(r'<script>window\.__playinfo__=({.+?})</script>', html)
                if playinfo_match:
                    playinfo = json.loads(playinfo_match.group(1))
                    data_obj = playinfo.get('data', {})
                    
                    # 优先durl格式
                    if 'durl' in data_obj:
                        for i, item in enumerate(data_obj['durl'][:3]):
                            video_url = item.get('url')
                            if video_url and video_url not in found_urls:
                                found_urls.add(video_url)
                                formats.append({
                                    'quality': f'视频源 {i+1}',
                                    'url': video_url,
                                    'type': 'direct',
                                    'referer': referer
                                })
                    
                    # dash格式
                    elif 'dash' in data_obj:
                        dash = data_obj['dash']
                        video_list = dash.get('video', [])
                        
                        for video in video_list[:3]:
                            base_url = video.get('baseUrl') or video.get('base_url')
                            if base_url and base_url not in found_urls:
                                found_urls.add(base_url)
                                qid = video.get('id', 0)
                                quality_name = quality_map.get(qid, f'清晰度{qid}')
                                formats.append({
                                    'quality': f'{quality_name} (DASH)',
                                    'url': base_url,
                                    'type': 'direct',
                                    'referer': referer
                                })
            except Exception as e:
                pass
        
        return formats


class YouTubeParser(VideoParser):
    """YouTube视频解析器"""
    
    def parse(self):
        try:
            # 提取视频ID
            parsed = urlparse(self.url)
            video_id = parse_qs(parsed.query).get('v', [''])[0]
            
            if not video_id:
                # 尝试短链接格式
                if '/shorts/' in self.url:
                    video_id = self.url.split('/shorts/')[-1].split('?')[0]
                elif 'youtu.be/' in self.url:
                    video_id = self.url.split('youtu.be/')[-1].split('?')[0]
            
            if not video_id:
                return {'error': '无法识别YouTube视频ID'}
            
            # 使用YouTube oEmbed API获取基本信息
            oembed_url = f'https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json'
            
            try:
                resp = self.session.get(oembed_url, headers=self.headers, timeout=10)
                if resp.status_code == 200:
                    oembed_data = resp.json()
                    title = oembed_data.get('title', 'YouTube Video')
                    author = oembed_data.get('author_name', 'Unknown')
                else:
                    title = f'YouTube Video ({video_id})'
                    author = 'Unknown'
            except:
                title = f'YouTube Video ({video_id})'
                author = 'Unknown'
            
            # 构建结果
            result = {
                'title': title,
                'description': '',
                'thumbnail': f'https://img.youtube.com/vi/{video_id}/maxresdefault.jpg',
                'author': author,
                'duration': 0,
                'formats': []
            }
            
            # 添加格式选项
            result['formats'].append({
                'quality': '在线播放 (YouTube)',
                'url': f'https://www.youtube.com/watch?v={video_id}',
                'type': 'web'
            })
            
            result['formats'].append({
                'quality': '嵌入播放器',
                'url': f'https://www.youtube.com/embed/{video_id}',
                'type': 'embed'
            })
            
            return result
            
        except Exception as e:
            return {'error': f'解析失败: {str(e)}'}


class DouyinParser(VideoParser):
    """抖音视频解析器"""
    
    def parse(self):
        try:
            # 处理抖音短链接
            if 'v.douyin.com' in self.url:
                # 获取重定向后的URL
                resp = self.session.head(self.url, headers=self.headers, allow_redirects=True, timeout=10)
                self.url = resp.url
            
            # 提取视频ID
            video_id_match = re.search(r'/video/(\d+)', self.url)
            if not video_id_match:
                return {'error': '无法识别抖音视频ID'}
            
            video_id = video_id_match.group(1)
            
            # 返回基本信息（抖音需要签名，完整解析较复杂）
            result = {
                'title': f'抖音视频 ({video_id})',
                'description': '抖音视频需要额外的签名验证，请使用抖音官方APP下载',
                'thumbnail': '',
                'author': 'Unknown',
                'duration': 0,
                'formats': []
            }
            
            result['formats'].append({
                'quality': '在线播放',
                'url': self.url,
                'type': 'web'
            })
            
            return result
            
        except Exception as e:
            return {'error': f'解析失败: {str(e)}'}


class WeiboParser(VideoParser):
    """微博视频解析器"""
    
    def parse(self):
        try:
            # 提取视频ID
            video_id_match = re.search(r'/(\d+):(\w+)', self.url) or re.search(r'/tv/show/(\d+):(\w+)', self.url)
            
            # 尝试获取页面内容
            resp = self.session.get(self.url, headers=self.headers, timeout=10)
            html = resp.text
            
            # 尝试提取标题
            title_match = re.search(r'<title>(.*?)</title>', html)
            title = title_match.group(1).strip() if title_match else '微博视频'
            title = title.replace('_微博', '').replace('- 微博', '')
            
            # 尝试提取视频URL
            video_urls = []
            
            # 查找video标签中的src
            video_matches = re.findall(r'"(https?://[^"]*\.mp4[^"]*)"', html)
            for url in video_matches:
                video_urls.append(unquote(url))
            
            result = {
                'title': title,
                'description': '',
                'thumbnail': '',
                'author': 'Unknown',
                'duration': 0,
                'formats': []
            }
            
            if video_urls:
                seen = set()
                for i, url in enumerate(video_urls[:3]):  # 最多3个
                    if url not in seen:
                        seen.add(url)
                        result['formats'].append({
                            'quality': f'视频源 {i+1}',
                            'url': url,
                            'type': 'direct'
                        })
            else:
                result['formats'].append({
                    'quality': '在线播放',
                    'url': self.url,
                    'type': 'web'
                })
            
            return result
            
        except Exception as e:
            return {'error': f'解析失败: {str(e)}'}


class GeneralParser(VideoParser):
    """通用视频解析器 - 尝试从页面中提取视频"""
    
    def parse(self):
        try:
            resp = self.session.get(self.url, headers=self.headers, timeout=15)
            html = resp.text
            
            # 提取标题
            title_match = re.search(r'<title[^>]*>(.*?)</title>', html, re.DOTALL | re.IGNORECASE)
            title = '未知标题'
            if title_match:
                title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
                title = title[:100]  # 限制长度
            
            result = {
                'title': title,
                'description': '',
                'thumbnail': '',
                'author': 'Unknown',
                'duration': 0,
                'formats': []
            }
            
            # 尝试提取视频URL
            video_patterns = [
                r'"(https?://[^"]*\.mp4[^"]*)"',
                r'"(https?://[^"]*\.m3u8[^"]*)"',
                r"'(https?://[^']*\.mp4[^']*)'",
                r'src="(https?://[^"]*video[^"]*)"',
                r'"url":"(https?://[^"]*video[^"]*)"',
                r'"playUrl":"([^"]+)"',
                r'"videoUrl":"([^"]+)"',
                r'video_src["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'sources?:\s*\[\s*"([^"]+)"',
            ]
            
            found_urls = set()
            for pattern in video_patterns:
                matches = re.findall(pattern, html)
                for match in matches:
                    try:
                        url = unquote(match).replace('\\/', '/')
                        if url.startswith('http') and url not in found_urls:
                            found_urls.add(url)
                    except:
                        continue
            
            # 添加找到的URL
            for i, url in enumerate(list(found_urls)[:5]):
                result['formats'].append({
                    'quality': f'视频源 {i+1}',
                    'url': url,
                    'type': 'direct' if '.mp4' in url else 'm3u8'
                })
            
            # 如果没有找到直接视频链接，添加原页面
            if not result['formats']:
                result['formats'].append({
                    'quality': '原页面',
                    'url': self.url,
                    'type': 'web'
                })
            
            return result
            
        except Exception as e:
            return {'error': f'解析失败: {str(e)}'}


def get_parser(url, user_agent='pc', fake_ip=None):
    """根据URL获取对应的解析器"""
    url_lower = url.lower()
    
    if 'bilibili.com' in url_lower or 'b23.tv' in url_lower:
        return BilibiliParser(url, user_agent, fake_ip)
    elif 'youtube.com' in url_lower or 'youtu.be' in url_lower:
        return YouTubeParser(url, user_agent, fake_ip)
    elif 'douyin.com' in url_lower:
        return DouyinParser(url, user_agent, fake_ip)
    elif 'weibo.com' in url_lower:
        return WeiboParser(url, user_agent, fake_ip)
    else:
        return GeneralParser(url, user_agent, fake_ip)


def generate_fake_ip():
    """生成随机IP"""
    import random
    return f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 255)}"


# ============== Flask Routes ==============

@app.route('/')
def index():
    """首页"""
    return render_template('index.html')


@app.route('/api/parse', methods=['POST'])
def parse_video():
    """解析视频API"""
    data = request.json
    url = data.get('url', '').strip()
    user_agent = data.get('user_agent', 'pc')
    use_fake_ip = data.get('fake_ip', False)
    
    if not url:
        return jsonify({'error': '请输入视频URL'}), 400
    
    # 确保URL格式正确
    if not url.startswith('http'):
        url = 'https://' + url
    
    # 生成假IP
    fake_ip = generate_fake_ip() if use_fake_ip else None
    
    # 获取对应的解析器
    parser = get_parser(url, user_agent, fake_ip)
    
    # 解析视频
    result = parser.parse()
    
    if 'error' in result:
        return jsonify(result), 400
    
    return jsonify(result)


@app.route('/api/proxy')
def proxy():
    """代理请求，用于绕过跨域和Referer限制"""
    url = request.args.get('url')
    referer = request.args.get('referer', '')
    
    if not url:
        return jsonify({'error': '缺少URL参数'}), 400
    
    try:
        headers = {
            'User-Agent': USER_AGENTS['pc'],
            'Accept': '*/*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        
        # 自动判断或手动指定referer
        if not referer:
            if 'bilibili' in url or 'bilivideo' in url or 'akamaized' in url:
                referer = 'https://www.bilibili.com'
            elif 'douyin' in url:
                referer = 'https://www.douyin.com'
        
        if referer:
            headers['Referer'] = referer
        
        # 支持Range请求（视频拖动）
        range_header = request.headers.get('Range')
        if range_header:
            headers['Range'] = range_header
        
        resp = requests.get(url, headers=headers, stream=True, timeout=60)
        
        excluded_headers = ['content-encoding', 'transfer-encoding', 'connection']
        response_headers = [(name, value) for (name, value) in resp.raw.headers.items() 
                           if name.lower() not in excluded_headers]
        
        return Response(resp.iter_content(chunk_size=8192), resp.status_code, response_headers)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download')
def download():
    """下载视频（代理）- 支持B站等需要Referer的视频"""
    url = request.args.get('url')
    filename = request.args.get('filename', 'video.mp4')
    referer = request.args.get('referer', '')
    
    if not url:
        return jsonify({'error': '缺少URL参数'}), 400
    
    try:
        headers = {
            'User-Agent': USER_AGENTS['pc'],
            'Accept': '*/*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        
        # 根据URL自动判断Referer
        if not referer:
            if 'bilibili' in url or 'bilivideo' in url or 'akamaized' in url:
                referer = 'https://www.bilibili.com'
            elif 'douyin' in url:
                referer = 'https://www.douyin.com'
        
        if referer:
            headers['Referer'] = referer
        
        # 获取原始请求中的Range头（支持断点续传）
        range_header = request.headers.get('Range')
        if range_header:
            headers['Range'] = range_header
        
        resp = requests.get(url, headers=headers, stream=True, timeout=120)
        
        # 构建响应头
        response_headers = {
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Accept-Ranges': 'bytes',
        }
        
        # 复制重要的响应头
        for header in ['Content-Type', 'Content-Length', 'Content-Range']:
            if header in resp.headers:
                response_headers[header] = resp.headers[header]
        
        return Response(
            resp.iter_content(chunk_size=8192),
            resp.status_code,
            headers=response_headers
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
