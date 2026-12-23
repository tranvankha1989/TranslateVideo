---
title: YuE2 Music Worker
emoji: 🎵
colorFrom: indigo
colorTo: pink
sdk: docker
app_port: 7860
startup_duration_timeout: 1h
suggested_hardware: t4-small
pinned: false
license: cc-by-nc-4.0
short_description: YuE2 AI song generation worker for self-tts
---

# 🎵 YuE2 Music Worker

Máy chủ tạo bài hát AI bằng **YuE2-3B** cho trang **Tạo nhạc** của app self-tts — cùng mã với notebook Kaggle,
chạy trên GPU riêng của Hugging Face.

- Địa chỉ dán vào app: `https://<chủ>-<tên-space>.hf.space`
- Mật khẩu: Secret `MUSIC_WORKER_KEY` của Space
- Tự **Pause** sau `IDLE_MINUTES` phút (mặc định 30) không có việc để thôi tính tiền GPU — cần Secret `HF_TOKEN` quyền *write*.
  Bật lại: mở trang Space → **Restart**.

Model YuE2 theo giấy phép **CC BY-NC 4.0**: chỉ dùng cá nhân, phi thương mại.
