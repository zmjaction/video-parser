#!/usr/bin/env python3
"""
视频解析工具启动脚本
"""

import os
import sys
import subprocess

def check_dependencies():
    """检查并安装依赖"""
    try:
        import flask
        import flask_cors
        import requests
    except ImportError:
        print("正在安装依赖...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("依赖安装完成！")

def main():
    """主函数"""
    # 检查依赖
    check_dependencies()
    
    # 导入Flask应用
    from app import app
    
    # 获取端口
    port = int(os.environ.get('PORT', 5000))
    
    print("""
╔═══════════════════════════════════════════════════════════════╗
║                    视频解析工具                               ║
║              Video Parser Tool                                ║
╠═══════════════════════════════════════════════════════════════╣
║  服务地址: http://localhost:{:<5}                          ║
║  按 Ctrl+C 停止服务                                          ║
╚═══════════════════════════════════════════════════════════════╝
    """.format(port))
    
    # 启动服务
    app.run(
        host='0.0.0.0',
        port=port,
        debug=True,
        threaded=True
    )

if __name__ == '__main__':
    main()
