import type { Weapon } from "./types";

type Layout = "sheet" | "long" | "bow" | "float" | "star";
interface Style {
  group: string;
  label: string;
  how: string; // nhân vật sẽ đánh thế nào
  layout: Layout;
  shape: string; // hình dáng để AI vẽ đúng tỉ lệ
}

/** Cách đánh cho món tự thêm. Khóa là món gốc, khớp STYLES trong arsenal.py. */
export const FIGHT_STYLES: Record<Weapon, Style> = {
  sword: { group: "Kiếm", label: "Kiếm dài", how: "chém, đâm, có vỏ đeo bên hông", layout: "sheet", shape: "Kiếm lưỡi thẳng, hai cạnh sắc, mũi nhọn. Lưỡi dài gấp khoảng 4 lần chuôi." },
  short_sword: { group: "Kiếm", label: "Kiếm ngắn", how: "áp sát, đâm nhanh", layout: "sheet", shape: "Kiếm ngắn, bản hơi rộng, hai cạnh sắc. Lưỡi dài gấp khoảng 2 lần chuôi." },
  great_sword: { group: "Kiếm", label: "Kiếm lớn", how: "hai tay bổ xuống, chậm mà nặng, đeo sau lưng", layout: "sheet", shape: "Kiếm rất to, bản rộng gấp ba kiếm thường, chuôi dài cho hai tay. Lưỡi dài gấp khoảng 4 lần chuôi." },
  twin_swords: { group: "Kiếm", label: "Đôi kiếm", how: "mỗi tay một thanh, chém liên tục", layout: "sheet", shape: "Chỉ vẽ MỘT thanh, app tự làm thanh thứ hai giống hệt. Kiếm mảnh, hai cạnh sắc. Lưỡi dài gấp khoảng 4 lần chuôi." },
  tang_blade: { group: "Đao", label: "Đao dài", how: "chém bằng một lưỡi", layout: "sheet", shape: "Đao một lưỡi, sống dày, mũi vát. Lưỡi dài gấp khoảng 4 lần chuôi." },
  twin_blades: { group: "Đao", label: "Đôi đao", how: "mỗi tay một thanh, chém chéo", layout: "sheet", shape: "Chỉ vẽ MỘT thanh, app tự làm thanh thứ hai giống hệt. Đao ngắn một lưỡi, hơi cong. Lưỡi dài gấp khoảng 3 lần chuôi." },
  heavy_blade: { group: "Đao", label: "Đao bản lớn", how: "chém bổ thật nặng, đeo sau lưng", layout: "sheet", shape: "Đại đao bản rất rộng, một lưỡi, sống dày. Lưỡi dài gấp khoảng 4 lần chuôi." },
  spear: { group: "Cán dài", label: "Thương, giáo", how: "đâm tới, hai tay cầm cán", layout: "long", shape: "Cán thẳng rất dài và mảnh, mũi nhọn chỉ chiếm khoảng một phần bảy chiều dài." },
  great_blade: { group: "Cán dài", label: "Đại đao cán dài", how: "quét ngang, bổ xuống", layout: "long", shape: "Cán thẳng dài, đầu gắn lưỡi đao lớn chiếm khoảng một phần tư chiều dài." },
  sickle: { group: "Cán dài", label: "Lưỡi hái", how: "móc, quét vòng", layout: "long", shape: "Cán thẳng dài, đầu có lưỡi hái cong lớn quay xuống dưới." },
  staff: { group: "Cán dài", label: "Côn, gậy", how: "múa, quét, đập bằng cả hai đầu", layout: "long", shape: "Gậy thẳng dài, đều từ đầu tới cuối, hai đầu có trang trí gọn." },
  great_axe: { group: "Cán dài", label: "Rìu, búa lớn", how: "vung hai tay, bổ thật nặng", layout: "long", shape: "Cán dài chắc, đầu rìu hoặc đầu búa lớn chiếm khoảng một phần tư chiều dài." },
  magic_staff: { group: "Pháp khí, pháp bảo", label: "Gậy phép", how: "giơ gậy, bắn phép từ đầu gậy", layout: "long", shape: "Gậy phép thẳng dài, đầu gậy gắn ngọc hoặc tinh thể." },
  god_seal: { group: "Pháp khí, pháp bảo", label: "Bảo vật giáng xuống", how: "bay lên, phóng to rồi đè xuống đầu đối thủ", layout: "float", shape: "Một bảo vật nguyên khối, ví dụ ấn, chuông, tháp, đỉnh." },
  spirit_orb: { group: "Pháp khí, pháp bảo", label: "Bảo vật bay theo", how: "lơ lửng bên tay, lao vào đối thủ kèm phép", layout: "float", shape: "Một bảo vật nhỏ nguyên khối, ví dụ ngọc, gương, hồ lô, đèn." },
  long_bow: { group: "Cung nỏ", label: "Cung dài", how: "giương cung, kéo dây, bắn tên từ xa", layout: "bow", shape: "Cây cung dài, cánh cung cong đều, chỗ tay cầm ở chính giữa." },
  short_bow: { group: "Cung nỏ", label: "Cung ngắn", how: "bắn nhanh, vừa di chuyển vừa bắn", layout: "bow", shape: "Cây cung ngắn gọn, cánh cung cong mạnh, chỗ tay cầm ở chính giữa." },
  crossbow: { group: "Cung nỏ", label: "Nỏ", how: "giơ ngang ngắm, bắn tên từ xa", layout: "long", shape: "Cây nỏ nhìn ngang, báng bên trái, đầu nỏ bên phải, không lắp tên." },
  knives: { group: "Ám khí", label: "Ám khí phóng thẳng", how: "phóng từng cái, mũi bay trước", layout: "long", shape: "Một món nhỏ, thon, ví dụ phi đao, kim, phi tiêu nhọn." },
  stars: { group: "Ám khí", label: "Ám khí xoay tròn", how: "ném từng cái, vừa bay vừa xoay", layout: "star", shape: "Một món dẹt nhiều cánh đều nhau, ví dụ phi tiêu sao, vòng dao." },
  iron_fan: { group: "Khác", label: "Quạt", how: "quạt ra luồng gió", layout: "long", shape: "Quạt xòe rộng, chốt quạt bên trái, vành quạt xòe sang bên phải." },
  judge_brush: { group: "Khác", label: "Bút, đoản côn", how: "điểm, chọc ở tầm gần", layout: "long", shape: "Cán thẳng ngắn, đầu nhọn, cả món dài khoảng một cánh tay." },
};

const FIVE = `BỐ CỤC: 5 hình của CÙNG một món, xếp thành 5 hàng từ trên xuống. Hình nào cũng nằm ngang, chuôi bên TRÁI, mũi bên PHẢI.
Hàng 1: nhìn thẳng vào mặt phẳng của lưỡi, dài gần hết bề ngang tấm hình.
Hàng 2: xoay quanh trục dọc 90 độ, nhìn vào cạnh sắc nên lưỡi rất mỏng, dài bằng hàng 1.
Hàng 3: mũi chĩa chếch về phía người xem, phối cảnh mạnh: mũi to và gần, chuôi nhỏ và xa.
Hàng 4: mũi chĩa chếch ra xa người xem: chuôi to và gần, mũi nhỏ và xa.
Hàng 5: vỏ để riêng, không có vũ khí bên trong, nhìn thẳng như hàng 1, miệng vỏ bên TRÁI.
- Chắn tay phải nhô rõ ra hai bên so với chuôi.
- Năm hình phải là cùng một món: cùng chắn tay, cùng màu, cùng hoa văn, chỉ khác góc nhìn. Các hình rời nhau, không chạm nhau.`;

const LAYOUT: Record<Layout, [string, string]> = {
  sheet: ["ngang tỉ lệ 3:2", FIVE],
  long: ["ngang tỉ lệ 3:2", "BỐ CỤC: chỉ MỘT món, nằm ngang thật thẳng, nhìn từ bên cạnh, không phối cảnh. Đầu cầm bên TRÁI, đầu đánh bên PHẢI, dài gần hết bề ngang tấm hình."],
  bow: ["dọc tỉ lệ 2:3", "BỐ CỤC: chỉ MỘT cây cung, dựng đứng, nhìn từ bên cạnh. Bụng cung cong về bên PHẢI, hai đầu cung ở bên TRÁI, cao gần hết tấm hình.\n- KHÔNG vẽ dây cung, KHÔNG vẽ mũi tên: app tự vẽ dây để kéo được."],
  float: ["vuông tỉ lệ 1:1", "BỐ CỤC: chỉ MỘT món, đứng thẳng, nhìn chính diện, nằm giữa tấm hình."],
  star: ["vuông tỉ lệ 1:1", "BỐ CỤC: chỉ MỘT món, nhìn thẳng vào mặt dẹt, nằm chính giữa tấm hình."],
};

/** Câu lệnh vẽ vũ khí mới. Bố cục theo cách đánh để app biết chỗ nào là tay cầm, chỗ nào là mũi. */
export function weaponPrompt(name: string, base: Weapon, wish: string): string {
  const s = FIGHT_STYLES[base];
  const [ratio, layout] = LAYOUT[s.layout];
  const green = /xanh (lá|lục|ngọc|rêu)|màu lục|ngọc bích|phỉ thúy/i.test(`${name} ${wish}`);
  return `Vẽ MỘT tấm hình ${ratio} làm hình vũ khí cho phim hoạt hình của tôi. Chỉ vẽ vũ khí, không vẽ người, không vẽ bàn tay.

VŨ KHÍ: ${name.trim() || s.label}.
- Hình dáng: ${s.shape}${wish.trim() ? `\n- Thiết kế: ${wish.trim()}` : "\n- Thiết kế: tự nghĩ theo tên gọi, đẹp và dễ nhận ra."}

PHONG CÁCH: hoạt hình 2D kiếm hiệp, viền đậm sắc nét, màu phẳng, một lớp bóng.

${layout}

BẮT BUỘC
- Nền phẳng một màu ${green ? "hồng cánh sen rực #FF00FF" : "xanh lá rực #00FF00"} trên toàn tấm hình, không chuyển màu. Không dùng màu nền này trên vũ khí.
- Không bị cắt ở mép, chừa khoảng trống quanh hình.
- Không chữ, không số, không khung, không đường kẻ, không bóng đổ, không hào quang, không khói, không tia sáng bay ra ngoài.
`;
}
