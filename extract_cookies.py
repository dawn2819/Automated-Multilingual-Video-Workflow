import sys
import os
import shutil
from pathlib import Path

# Force UTF-8 output on Windows terminal to prevent UnicodeEncodeError
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parent / "backend"))

from app.config import STORAGE_DIR
import yt_dlp

def main():
    cookies_path = STORAGE_DIR / "cookies.txt"
    print("==========================================================")
    print("       CÔNG CỤ TỰ ĐỘNG TRÍCH XUẤT COOKIES TRÌNH DUYỆT")
    print("==========================================================")
    print("LƯU Ý: Vui lòng ĐÓNG trình duyệt Edge hoặc Chrome đang mở")
    print("trên máy tính của bạn trước khi chạy để tránh lỗi khóa file.")
    print("==========================================================\n")
    
    browsers = ['edge', 'chrome', 'firefox', 'opera', 'brave']
    success = False
    
    for browser in browsers:
        print(f"[+] Đang thử trích xuất cookie từ trình duyệt: {browser.upper()}...")
        try:
            ydl_opts = {
                'cookiesfrombrowser': (browser,),
                'quiet': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                cookiejar = ydl.cookiejar
                
                # Write to netscape cookie format
                with open(cookies_path, "w", encoding="utf-8") as f:
                    f.write("# Netscape HTTP Cookie File\n")
                    f.write("# This file was generated automatically by AI Media Localization Factory\n\n")
                    count = 0
                    for cookie in cookiejar:
                        domain = cookie.domain
                        # Netscape format requires domain flag
                        domain_flag = "TRUE" if domain.startswith(".") else "FALSE"
                        path = cookie.path
                        path_flag = "TRUE" if cookie.secure else "FALSE"
                        expires = str(cookie.expires) if cookie.expires else "0"
                        name = cookie.name
                        value = cookie.value
                        
                        f.write(f"{domain}\t{domain_flag}\t{path}\t{path_flag}\t{expires}\t{name}\t{value}\n")
                        count += 1
            
            if count > 0:
                print(f"[OK] Đã trích xuất thành công {count} cookies từ {browser.upper()}!")
                print(f"[OK] Đã lưu tệp tại: {cookies_path}")
                success = True
                break
            else:
                print(f"[-] Không tìm thấy cookie nào trong trình duyệt {browser.upper()}.")
        except Exception as e:
            err_str = str(e)
            if "Permission denied" in err_str or "locked" in err_str.lower() or "copy" in err_str.lower():
                print(f"[!] Lỗi: Trình duyệt {browser.upper()} đang mở và bị khóa. Vui lòng đóng hẳn trình duyệt này.")
            else:
                print(f"[-] Bỏ qua {browser.upper()}: {err_str}")
            print()
            
    if success:
        print("\n==========================================================")
        print(" THÀNH CÔNG: Tệp cookies.txt đã được tạo và lưu trữ.")
        print(" Bây giờ bạn có thể khởi động lại server và mở trình duyệt")
        print(" sử dụng dịch vụ tải video bình thường!")
        print("==========================================================")
    else:
        print("\n==========================================================")
        print(" THẤT BẠI: Không thể trích xuất cookie từ bất kỳ trình duyệt nào.")
        print(" Gợi ý: Hãy chắc chắn đã ĐÓNG HOÀN TOÀN trình duyệt Edge/Chrome")
        print(" rồi thử chạy lại công cụ này.")
        print("==========================================================")

if __name__ == "__main__":
    main()
