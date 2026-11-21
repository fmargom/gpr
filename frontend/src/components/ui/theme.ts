export const THEME_KEY = "gpr-theme";

/** Se inyecta en <head> (layout.tsx) para fijar el tema antes del primer pintado (sin parpadeo). */
export const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem("${THEME_KEY}");if(!t){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.dataset.theme=t}catch(e){document.documentElement.dataset.theme="light"}})();`;
