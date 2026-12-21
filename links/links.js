// The video defaults to the English trailer for languages without a local upload.
const translations = {
  en: {
    headline: "Measure your snake from a photo",
    action: "Measure online",
    diary: "Reptile care journal",
    watch: "How to measure a snake from a photo",
    video: "JCe_djlbVgs",
  },
  ru: {
    headline: "Измерьте змею по фото",
    action: "Измерить онлайн",
    diary: "Дневник ухода за рептилиями",
    watch: "Как измерить змею по фото",
    video: "AhSuTGrrcgc",
  },
  es: {
    headline: "Mide tu serpiente con una foto",
    action: "Medir en línea",
    diary: "Diario de cuidados para reptiles",
    watch: "Cómo medir una serpiente con una foto",
    video: "7t_VQTR-G98",
  },
  fr: {
    headline: "Mesurez votre serpent sur photo",
    action: "Mesurer en ligne",
    diary: "Carnet de suivi des reptiles",
    watch: "Comment mesurer un serpent sur photo",
    video: "88Gl0YKJZGM",
  },
  de: {
    headline: "Schlangenlänge per Foto messen",
    action: "Online messen",
    diary: "Pflegetagebuch für Reptilien",
    watch: "Eine Schlange auf einem Foto messen",
    video: "LIuBaVGsulY",
  },
  pt: {
    headline: "Meça sua cobra pela foto",
    action: "Medir online",
    diary: "Diário de cuidados com répteis",
    watch: "Como medir uma cobra pela foto",
    video: "-V-MZ3zSrLI",
  },
  it: {
    headline: "Misura il tuo serpente da una foto",
    action: "Misura online",
    diary: "Diario per la cura dei rettili",
    watch: "Come misurare un serpente da una foto",
    video: "Rfxh2jhvlTk",
  },
  uk: {
    headline: "Виміряйте змію за фото",
    action: "Виміряти онлайн",
    diary: "Щоденник догляду за рептиліями",
    watch: "Як виміряти змію за фото",
    video: "M8dokKJOx-Q",
  },
  nl: {
    headline: "Meet je slang op een foto",
    action: "Online meten",
    diary: "Verzorgingsdagboek voor reptielen",
    watch: "Een slang meten op een foto",
    video: "ZILQd_bz31M",
  },
  pl: {
    headline: "Zmierz węża ze zdjęcia",
    action: "Zmierz online",
    diary: "Dziennik opieki nad gadami",
    watch: "Jak zmierzyć węża ze zdjęcia",
    video: "hi5YvnWFRo0",
  },
  ja: {
    headline: "写真からヘビの長さを測定",
    action: "オンラインで測る",
    diary: "爬虫類の飼育日記",
    watch: "写真からヘビの長さを測る方法",
  },
  ko: {
    headline: "사진으로 뱀 길이 측정",
    action: "온라인으로 측정",
    diary: "파충류 사육 일지",
    watch: "사진으로 뱀 길이 재는 방법",
  },
  ar: {
    headline: "قِس طول ثعبانك من صورة",
    action: "القياس عبر الإنترنت",
    diary: "يوميات العناية بالزواحف",
    watch: "كيف تقيس طول ثعبان من صورة",
  },
};

const byId = (id) => document.getElementById(id);
const supported = (code) => Object.prototype.hasOwnProperty.call(translations, code);
const iphoneOrIPad =
  /iPad|iPhone|iPod/.test(navigator.userAgent) ||
  (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const android = /Android/i.test(navigator.userAgent);

function chooseLanguage(code) {
  const t = translations[code];
  document.documentElement.lang = code;
  document.documentElement.dir = code === "ar" ? "rtl" : "ltr";
  byId("lang").value = code;
  byId("code").textContent = code.toUpperCase();
  for (const id of ["headline", "diary", "action", "watch"]) byId(id).textContent = t[id];
  byId("video").href = "https://www.youtube.com/watch?v=" + (t.video || translations.en.video);

  // Keep using the live store listings until the social pages have passed review.
  const site = "https://snakemeasurer.com/" + (code === "en" ? "" : code + "/");
  byId("site").href = site;
  byId("sm").href = iphoneOrIPad
    ? "https://apps.apple.com/app/snake-measurer/id6760619393"
    : android
      ? "https://play.google.com/store/apps/details?id=app.serpwidgets.snakemeasurer"
      : site;
}

const requested = new URLSearchParams(location.search).get("lang");
const preferred = [requested, ...(navigator.languages || [navigator.language])]
  .filter(Boolean)
  .map((tag) => tag.toLowerCase().split("-")[0]);
chooseLanguage(preferred.find(supported) || "en");
byId("lang").addEventListener("change", (event) => {
  const code = event.target.value;
  chooseLanguage(code);
  const url = new URL(location.href);
  url.searchParams.set("lang", code);
  history.replaceState(null, "", url);
});
