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
    """B站视频解析器"""
    
    def parse(self):
        try:
            # 提取BV号或av号
            bvid_match = re.search(r'BV\w+', self.url)
            avid_match = re.search(r'av(\d+)', self.url)
            
            if bvid_match:
                bvid = bvid_match.group()
                api_url = f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}'
            elif avid_match:
                avid = avid_match.group(1)
                api_url = f'https://api.bilibili.com/x/web-interface/view?aid={avid}'
            else:
                return {'error': '无法识别B站视频ID'}
            
            # 获取视频信息
            resp = self.session.get(api_url, headers=self.headers, timeout=10)
            data = resp.json()
            
            if data.get('code') != 0:
                return {'error': f"API错误: {data.get('message', '未知错误')}"}
            
            video_info = data['data']
            
            result = {
                'title': video_info.get('title', '未知标题'),
                'description': video_info.get('desc', ''),
                'thumbnail': video_info.get('pic', ''),
                'author': video_info.get('owner', {}).get('name', '未知作者'),
                'duration': video_info.get('duration', 0),
                'formats': []
            }
            
            # 获取视频下载地址需要登录，这里返回页面地址
            result['formats'].append({
                'quality': '在线播放',
                'url': self.url,
                'type': 'web'
            })
            
            return result
            
        except Exception as e:
            return {'error': f'解析失败: {str(e)}'}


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
    """代理请求，用于绕过跨域"""
    url = request.args.get('url')
    if not url:
        return jsonify({'error': '缺少URL参数'}), 400
    
    try:
        headers = {
            'User-Agent': USER_AGENTS['pc'],
            'Referer': request.headers.get('Referer', ''),
        }
        
        resp = requests.get(url, headers=headers, stream=True, timeout=30)
        
        excluded_headers = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
        headers = [(name, value) for (name, value) in resp.raw.headers.items() 
                   if name.lower() not in excluded_headers]
        
        return Response(resp.content, resp.status_code, headers)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download')
def download():
    """下载视频（代理）"""
    url = request.args.get('url')
    filename = request.args.get('filename', 'video')
    
    if not url:
        return jsonify({'error': '缺少URL参数'}), 400
    
    try:
        headers = {
            'User-Agent': USER_AGENTS['pc'],
        }
        
        resp = requests.get(url, headers=headers, stream=True, timeout=120)
        
        return Response(
            resp.iter_content(chunk_size=8192),
            content_type=resp.headers.get('content-type', 'application/octet-stream'),
            headers={
                'Content-Disposition': f'attachment; filename="{filename}"'
            }
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
