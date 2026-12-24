"""
modal_cli.py — chạy công cụ dòng lệnh Modal từ thư mục riêng của app (app/services/music/modal_setup.py gọi file này).

Python đi kèm app bỏ qua PYTHONPATH nên phải tự thêm thư mục vào sys.path.
  python -X utf8 modal_cli.py <thư mục công cụ> <lệnh modal...>
  python -X utf8 modal_cli.py <thư mục công cụ> @secret <tên>   # mật khẩu đọc từ stdin, không lộ trên dòng lệnh
  python -X utf8 modal_cli.py <thư mục công cụ> @url <tên>
  python -X utf8 modal_cli.py <thư mục công cụ> @account
"""
import sys


def main() -> None:
    tool_dir, command, *args = sys.argv[1:]
    sys.path.insert(0, tool_dir)
    import modal

    if command == "@secret":
        values = {"MUSIC_WORKER_KEY": sys.stdin.readline().strip()}
        modal.Secret.objects.create(args[0], values, allow_existing=True)
        modal.Secret.from_name(args[0]).update(values)  # đã có sẵn thì create giữ mật khẩu cũ -> ghi đè
    elif command == "@url":
        print("URL=" + (modal.Function.from_name(args[0], "serve").get_web_url() or ""))
    elif command == "@account":
        from modal.config import _profile

        modal.Client.from_env().hello()  # token hết hạn / bị thu hồi -> báo lỗi ngay ở đây
        print(f"ACCOUNT={_profile}")
    else:
        from modal.__main__ import main as modal_main

        sys.argv = ["modal", command, *args]
        modal_main()


if __name__ == "__main__":
    main()
