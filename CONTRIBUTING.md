# Hướng dẫn Cộng tác viên Đưa Ứng dụng lên GHub Store

## 1. Cập nhật phiên bản mới cho ứng dụng đã có trên GHub
1. Đảm bảo đã cài GitHub CLI (`gh`) và đăng nhập (`gh auth login`).
2. Chạy `release_ghub.bat` trong repo ứng dụng của bạn.
3. Sau khi tạo GitHub Release thành công, script sẽ tự kích hoạt workflow `sync_external_apps.yml` trên `truonggiangle1997/ghub_store` để cập nhật `ghub_catalog.json` ngay lập tức (hoặc tự đồng bộ mỗi 15 phút).

---

## 2. Đưa một ứng dụng mới hoàn toàn lên GHub
Thực hiện 4 bước sau trên repo `truonggiangle1997/ghub_store`:

1. **Thêm icon**: đặt file PNG vuông tại `assets/icons/<app_id>.png`.
2. **Khai báo trong `ghub_catalog.json`**: thêm object vào mảng `"apps"` với `id`, `name`, `icon_url`, `description`, `category`, và `platforms` (`windows` hoặc `android`).
3. **Khai báo tự động đồng bộ trong `external_apps.json`**:
   ```json
   {
     "id": "<app_id>",
     "repo": "<owner>/<repo>",
     "platform": "windows",
     "exe_name": "<ten_file_chay>.exe"
   }
   ```
4. **Đính kèm `ghub_release.json` trong mỗi GitHub Release** của repo ứng dụng (hoặc dùng script `release_ghub.ps1` làm mẫu):
   ```json
   {
     "app_id": "<app_id>",
     "exe_name": "<ten_file_chay>.exe",
     "version": "1.0.0",
     "version_code": 1,
     "installer_type": "exe",
     "asset_name": "<app_id>-windows-setup.exe",
     "download_url": "https://github.com/<owner>/<repo>/releases/download/v1.0.0/<app_id>-windows-setup.exe",
     "file_size": "3.3 MB",
     "sha256": "<sha256_hex_lowercase>",
     "changelog": "• Mô tả thay đổi"
   }
   ```
