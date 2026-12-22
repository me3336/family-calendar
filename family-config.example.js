/*
 * family-config.js 예시 — 이 파일을 복사해 family-config.js 로 이름을 바꾸고 내용을 고치세요.
 * (family-config.js 는 개인정보라 .gitignore 로 GitHub에 올라가지 않습니다)
 */
window.FAMILY_DEFAULTS = {
  title: "우리 가족 캘린더",
  location: { name: "서울", lat: 37.5665, lon: 126.9780 },
  members: [
    { id: "1", name: "아빠", role: "아빠", birth: "1985-01-01", color: "#1677c8", kid: false, school: "" },
    { id: "2", name: "엄마", role: "엄마", birth: "1987-01-01", color: "#f2547d", kid: false, school: "" },
    { id: "3", name: "첫째", role: "첫째", birth: "2020-01-01", color: "#8b5cf6", kid: true,  school: "OO유치원" },
    { id: "4", name: "둘째", role: "둘째", birth: "2022-01-01", color: "#f59e0b", kid: true,  school: "OO어린이집" }
  ]
};
