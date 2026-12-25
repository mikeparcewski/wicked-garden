// Everything here comes from the installed Garden package, including both Wicked Sans weights.
// A data story can select this skin by name. It never supplies CSS, a logo or a font location.
import { readFileSync } from "node:fs";

export const lockup = '<span class="nm">Wicked Labs</span>';
export const header = '<div class="labs-head"><div class="lk">' + lockup + '</div></div>';
export const marginLabel = '<div id="labs-point" hidden></div>';

let compiled;
export function stylesheet() {
  if (compiled !== undefined) return compiled;
  const css = readFileSync(new URL("./stage.css", import.meta.url), "utf8");
  const resource = (file, type) => `url("data:${type};base64,${readFileSync(new URL(file, import.meta.url), "base64")}")`;
  compiled = css
    .replace("url(WickedSansA-Regular.woff2)", resource("WickedSansA-Regular.woff2", "font/woff2"))
    .replace("url(WickedSansA-SemiBold.woff2)", resource("WickedSansA-SemiBold.woff2", "font/woff2"))
    .replace("url(labs-bg.svg)", resource("labs-bg.svg", "image/svg+xml"))
    .replace("url(favicon.svg)", resource("favicon.svg", "image/svg+xml"));
  return compiled;
}
