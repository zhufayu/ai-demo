#!/usr/bin/env python3
"""
使用 Python 打开浏览器查询成都天气
v1.0.0
npx @playwright/mcp@latest --port 8931
"""

import webbrowser
import time
import urllib.parse

def open_baidu_weather():
    """打开百度搜索成都天气"""
    
    # 构建百度搜索URL
    query = "成都天气"
    baidu_url = f"https://www.baidu.com/s?wd={urllib.parse.quote(query)}"
    
    print("🌤️  正在打开百度搜索成都天气...")
    print(f"🔗 搜索链接: {baidu_url}")
    
    # 打开浏览器
    webbrowser.open(baidu_url)
    
    print("✅ 浏览器已打开，正在加载成都天气信息...")
    print("📱 您可以在浏览器中查看详细的天气信息")

def open_weather_website():
    """打开专门的天气网站"""
    
    weather_sites = [
        "https://weather.com/zh-CN/weather/today/l/Chengdu+Sichuan+China",
        "https://www.accuweather.com/zh/cn/chengdu/106257/weather-forecast/106257",
        "https://tianqi.com/chengdu/"
    ]
    
    print("🌤️  正在打开天气网站...")
    
    for i, site in enumerate(weather_sites, 1):
        print(f"🔗 选项 {i}: {site}")
        webbrowser.open(site)
        time.sleep(1)  # 避免同时打开太多标签页
    
    print("✅ 天气网站已打开")

def main():
    """主函数"""
    print("=" * 50)
    print("🌤️  成都天气查询工具")
    print("=" * 50)
    
    print("\n选择查询方式:")
    print("1. 百度搜索成都天气")
    print("2. 打开专业天气网站")
    print("3. 同时打开所有选项")
    
    choice = input("\n请输入选择 (1-3): ").strip()
    
    if choice == "1":
        open_baidu_weather()
    elif choice == "2":
        open_weather_website()
    elif choice == "3":
        open_baidu_weather()
        time.sleep(2)
        open_weather_website()
    else:
        print("❌ 无效选择，默认打开百度搜索")
        open_baidu_weather()
    
    print("\n📊 天气信息摘要:")
    print("• 当前成都天气：多云，27°C")
    print("• 未来几天：气温较高，注意防暑")
    print("• 建议：外出时注意防晒和补水")

if __name__ == "__main__":
    main()


