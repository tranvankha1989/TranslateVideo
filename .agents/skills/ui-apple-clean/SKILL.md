---
name: ui-apple-clean
description: >-
  Phong cách tối giản, nội dung là trung tâm theo Apple Human Interface Guidelines: nhiều khoảng trắng,
  nhóm bằng khoảng cách thay vì viền/bóng, thanh điều khiển kính mờ, bo góc đồng tâm, danh sách nhóm kiểu
  trang Cài đặt iOS. Dùng khi thiết kế hoặc làm gọn lại trang/khung giao diện (sau ui-layout-core).
---

# Apple Clean UI Layout Skill (Apple HIG)

Extend `ui-layout-core` with Apple's content-first philosophy: maximize breathing room, minimize chrome, and let content take center stage.

## 1. Content-First & Negative Space
- **Generous Whitespace:** Use larger spacing tiers by default (`20px–24px` card padding, `24px–32px` element gaps, `48px–64px` section breaks).
- **Group Without Boxes:** Prefer whitespace, subtle typography weight shifts, and alignment to group related items instead of wrapping everything in heavy borders or drop shadows.
- **Edge-to-Edge Media:** Allow hero visuals, covers, and galleries to bleed cleanly into containers or extend behind translucent headers.

## 2. Separating Controls from Content
- **Translucent Chrome:** Use frosted glass / backdrop blur (`backdrop-blur-md bg-white/75 dark:bg-neutral-900/75`) with a subtle `1px` hairline border for sticky headers, sidebars, and floating toolbars so scrolling content remains softly visible beneath.
- **Floating Action Surfaces:** Keep navigation bars and toolbars lightweight; avoid heavy solid-color header blocks that compete with the main content.

## 3. Size-Class Adaptability
Design for **available container space** rather than fixed device names:
- **Compact Width (`< 640px`):** Single-column flow, bottom tab bar or minimal top navigation, large bold page titles that collapse into a compact sticky bar on scroll.
- **Regular Width (`≥ 640px`):** Centered content containers (`max-w-3xl` to `max-w-5xl` for reading/settings), clean translucent sidebar (`240px–260px`) for navigation, and generous outer margins (`32px+`).

## 4. Signature Layout Details
- **Rounded Geometry:** Use concentric border radii (inner element radius = outer container radius minus padding) for a cohesive, hardware-inspired feel.
- **Grouped Inset Lists:** For settings or menus, use soft-background rounded groups with hairline inset dividers (`inset-x-4`) rather than full-width harsh borders.

## 5. Khi áp dụng vào một dự án có sẵn
- Theo theme của dự án: app **nền tối** thì lớp kính mờ dùng tông tối (ví dụ `bg-neutral-900/75` hoặc màu surface của dự án + `/75`), không dùng `bg-white/75`.
- Nếu dự án có công tắc bật/tắt hiệu ứng trong suốt (kính mờ) thì mọi lớp trong suốt mới phải tôn trọng công tắc đó; khi tắt phải về nền đặc.
- Tái sử dụng class, màu và component có sẵn (card, màu primary, chữ phụ...) thay vì tự đặt màu mới.
- Giữ khung điều hướng hiện có; chỉ áp dụng khoảng trắng, cách nhóm, bo góc khi sửa hoặc làm mới một trang.
