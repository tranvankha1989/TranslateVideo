---
name: ui-layout-core
description: >-
  Quy tắc nền cho MỌI việc làm giao diện (frontend, CSS, layout): lưới khoảng cách 8px,
  luật gần-xa (tighter inside, looser outside), phân cấp thị giác, khả năng tiếp cận.
  Luôn áp dụng trước, rồi mới thêm phong cách riêng (ví dụ ui-apple-clean).
---

# Core UI Layout & Spacing Rules

Apply these foundational, framework-agnostic rules to every interface before layering on style-specific patterns.

## 1. The 8px Spatial Grid
Never use arbitrary pixel values (e.g., `13px`, `22px`, `35px`). All spacing must follow an **8px base unit** (`2px` and `4px` are reserved strictly for micro-adjustments).

| Token | Value | Tailwind | Usage |
| :--- | :--- | :--- | :--- |
| `space-025` | `2px` | `0.5` | Hairline offsets, badge tweaks |
| `space-050` | `4px` | `1` | Tightly coupled inline pairs (icon + label) |
| `space-100` | `8px` | `2` | Compact control padding, closely related items |
| `space-150` | `12px` | `3` | Input padding, list item vertical rhythm |
| `space-200` | `16px` | `4` | **Base unit**: Default card padding, mobile margins, grid gutters |
| `space-300` | `24px` | `6` | Standard section/card padding, desktop gutters |
| `space-400` | `32px` | `8` | Major group separation, desktop outer margins |
| `space-600` | `48px+` | `12+` | Macro page section separation |

## 2. Law of Proximity
- **Tighter inside, looser outside:** Internal component padding must always be smaller than or equal to the gap between sibling components, which must be smaller than the gap between distinct page sections.
- **Optical Alignment:** Prioritize visual balance over mathematical bounding-box alignment when pairing icons with text or aligning rounded elements.

## 3. Visual Hierarchy & Clarity
- **Reading Flow:** Place the primary focal point (page title, primary KPI, or main CTA) at the top-left (for LTR languages).
- **Progressive Disclosure:** Keep primary views uncluttered. Tuck secondary actions, advanced filters, and rarely used settings into overflow menus (`...`), accordions, popovers, or drawers.
- **Readable Line Length:** Constrain long-form body text to `65ch–75ch` (`max-w-prose`) to prevent eye fatigue on wide screens.

## 4. Accessibility & Adaptability Baseline
- **Touch Targets:** Ensure interactive elements on touch/mobile viewports meet a minimum hit area of `44×44px` (or `48×48px`).
- **Safe Areas:** Never place interactive controls flush against viewport edges; enforce at least `16px` outer padding on mobile.
- **Dynamic Text Scaling:** Allow horizontal rows (e.g., label + value, button groups) to wrap or stack vertically when text scales up or viewport width shrinks. Never clip text with `overflow: hidden` unless intentional truncation (`truncate`) with a tooltip is used.

## 5. Khi áp dụng vào một dự án có sẵn
- Dùng thang khoảng cách sẵn có của framework (Tailwind: `p-2`=8px, `p-4`=16px, `p-6`=24px, `gap-8`=32px); tránh giá trị tùy ý kiểu `p-[13px]`.
- Nếu dự án đã có design tokens, theme, breakpoint riêng (ví dụ `2k:`) thì theo chúng; khoảng cách thêm vào vẫn phải nằm trên thang 8px.
- Sửa giao diện có sẵn thì làm từng phần, không đập đi bố cục người dùng đã quen nếu không được yêu cầu.
