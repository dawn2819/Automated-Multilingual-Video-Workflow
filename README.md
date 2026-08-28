# Automated Multilingual Video Workflow 🚀

**AI Media Localization Factory** - Dây chuyền tự động hóa bản địa hóa video đa ngôn ngữ sử dụng AI (Whisper, Ollama/Qwen, ChatTTS / Piper TTS, FFmpeg).

---

## 🌟 Tính năng chính

- **Thu thập Video đa nền tảng**: Tải video tự động từ Douyin, TikTok, YouTube Shorts, v.v. bằng `yt-dlp`.
- **Phân tách luồng Media**: Tách riêng Audio (gốc/nhạc nền) và Video bằng FFmpeg & Demucs.
- **Nhận diện giọng nói (Speech-to-Text)**: Tự động trích xuất phụ đề và mốc thời gian bằng OpenAI Whisper.
- **Dịch thuật & Bản địa hóa (LLM Translation)**: Sử dụng Ollama (Qwen2 / Llama3) dịch thuật văn bản tự nhiên, giữ nguyên ngữ cảnh.
- **Sinh giọng nói AI (Text-to-Speech)**: Tạo voice-over bản địa hóa với ChatTTS / Piper TTS (hỗ trợ giọng nam/nữ, điều chỉnh seed/tốc độ).
- **Trộn âm thanh & Render MP4**: Ghép voice-over mới, giữ lại nhạc nền gốc, nhúng phụ đề cứng và đảo gương video (Mirror) nếu cần.
- **Giao diện Web UI hiện đại**: Glassmorphism Web App (FastAPI + HTML/CSS/JS) trực quan, hiển thị tiến trình thời gian thực.
- **Tích hợp Ngrok / Cloudflare Tunnel**: Hỗ trợ truy cập Web UI từ xa qua miền cố định hoặc động.

---

## 🏗️ Kiến trúc hệ thống

```mermaid
graph TD
    A[Nguồn Video: Douyin/TikTok/YouTube] --> B[1. Video Collector]
    B --> C[2. Preprocessor: Audio/Video Split]
    C --> D[3. Speech To Text: Whisper]
    D --> E[4. LLM Translation: Ollama Qwen]
    E --> F[5. Voice Generation: ChatTTS / Piper]
    F --> G[6. Video Renderer: FFmpeg Mix & Subtitle]
    G --> H[Sản phẩm MP4 Bản địa hóa]
```

---

## 🚀 Hướng dẫn cài đặt & Chạy ứng dụng

### 1. Yêu cầu hệ thống
- **Hệ điều hành**: Windows 10/11
- **Python**: 3.10+ (đã kèm trong Virtual Environment `backend/venv`)
- **FFmpeg**: Đã được cài đặt hoặc sẵn sàng trong PATH hệ thống.
- **Ollama**: (Tùy chọn) Khởi chạy Ollama local để dịch LLM offline.

### 2. Khởi chạy nhanh
Chỉ cần nhấp đúp chuột vào tệp:
```bash
run.bat
```
Ứng dụng sẽ tự động:
1. Kích hoạt môi trường Python ảo `backend/venv`.
2. Khởi động API Server FastAPI tại `http://localhost:8000`.
3. Tự động thiết lập đường dẫn Tunnel công khai (Ngrok / Cloudflare).

---

## 🛠️ Cấu trúc thư mục

```
Automated-Multilingual-Video-Workflow/
├── backend/
│   ├── app/
│   │   ├── config.py         # Cấu hình ứng dụng
│   │   ├── main.py           # FastAPI Web Application & API endpoints
│   │   ├── core/             # Pipeline & Tunnel core handlers
│   │   └── modules/          # Collector, Preprocessor, Transcriber, Translator, Voice, Renderer
│   └── venv/                 # Python Virtual Environment
├── frontend/
│   ├── index.html            # Giao diện Web UI
│   ├── css/                  # Styling (Glassmorphism design system)
│   └── js/                   # App logic & REST API integration
├── storage/                  # Thư mục lưu trữ dự án & file tạm (Giữ riêng biệt)
├── run.bat                   # File khởi chạy 1-click
├── extract_cookies.py        # Công cụ trích xuất cookie trình duyệt
└── README.md
```

---

## 📜 Giấy phép & Miễn trừ trách nhiệm (Disclaimer)

Dự án được phát triển cho mục đích học tập, nghiên cứu và thử nghiệm công nghệ AI. Hãy đảm bảo tuân thủ điều khoản dịch vụ của các nền tảng nguồn và bản quyền nội dung khi sử dụng.
