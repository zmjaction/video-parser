# 视频解析工具 (Video Parser)

一个支持多平台的在线视频解析工具，可以解析 B站、YouTube、抖音、微博 等多个视频平台的真实地址。

## 🌟 功能特性

- ✅ **支持多平台**: Bilibili、YouTube、抖音、微博等
- ✅ **多种User-Agent**: 支持PC、移动端、搜索引擎蜘蛛模拟
- ✅ **IP模拟**: 随机IP模拟，绕过部分限制
- ✅ **视频预览**: 支持在线播放解析后的视频
- ✅ **一键下载**: 提供便捷的下载按钮
- ✅ **响应式设计**: 支持桌面和移动设备

## 🚀 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动服务

```bash
python start.py
```

或者使用 Flask 直接启动:

```bash
python app.py
```

访问 http://localhost:5000 即可使用。

### 使用 Gunicorn 部署 (生产环境)

```bash
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## 📖 使用说明

1. **复制链接**: 找到你想下载的视频，复制视频页面的URL链接
2. **粘贴解析**: 将链接粘贴到输入框，点击"开始解析"按钮
3. **下载视频**: 等待解析完成，选择你想要的格式下载或预览

## 🔧 API 接口

### 解析视频

```http
POST /api/parse
Content-Type: application/json

{
    "url": "https://www.bilibili.com/video/BVxxxxx",
    "user_agent": "pc",
    "fake_ip": false
}
```

响应:

```json
{
    "title": "视频标题",
    "description": "视频描述",
    "thumbnail": "封面图URL",
    "author": "作者名",
    "duration": 300,
    "formats": [
        {
            "quality": "高清",
            "url": "视频地址",
            "type": "direct"
        }
    ]
}
```

## 📝 支持的平台

| 平台 | 支持程度 | 说明 |
|------|---------|------|
| Bilibili | ⭐⭐⭐ | 支持获取视频信息 |
| YouTube | ⭐⭐⭐ | 支持基本信息解析 |
| 抖音 | ⭐⭐ | 支持短链接解析 |
| 微博 | ⭐⭐⭐ | 支持视频提取 |
| 其他网站 | ⭐⭐ | 通用解析器，尝试提取页面视频 |

## ⚠️ 免责声明

本工具仅供学习和研究使用，请遵守以下原则:

1. 请尊重版权，仅下载你有权访问的视频内容
2. 请勿将本工具用于商业用途
3. 请遵守各平台的使用协议和相关法律法规
4. 使用者需自行承担使用本工具的一切法律责任

## 🔒 隐私说明

- 本工具不会存储任何用户数据
- 解析请求直接发送到目标服务器
- 不会记录用户的解析历史

## 🛠️ 技术栈

- **后端**: Python + Flask
- **前端**: HTML5 + CSS3 + Vanilla JavaScript
- **样式**: 自定义 CSS (无框架依赖)

## 📄 开源协议

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request!

## 🔮 后续计划

- [ ] 支持更多视频平台
- [ ] 添加批量解析功能
- [ ] 支持视频格式转换
- [ ] 添加浏览器扩展
- [ ] 支持解析历史记录
