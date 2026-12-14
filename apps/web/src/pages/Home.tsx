import { Link } from "react-router";
import hero from "../assets/vista-hero.webp";
import { Icon } from "../components/Icon";
import { t } from "../i18n";

export function Home() {
  return (
    <section className="home-hero mx-auto max-w-[1480px]">
      <img src={hero} alt="" width={1600} height={900} />
      <div className="flex min-h-[inherit] flex-col justify-center p-6 text-[#f4f4f2] md:w-[55%] md:p-12 lg:p-16">
        <p className="mb-4 flex items-center gap-3 text-xs font-bold uppercase tracking-[0.18em] text-[#ff9a52]">
          <span aria-hidden="true" className="h-px w-7 bg-[#ff7926]" />
          {t("home.kicker")}
        </p>
        <h1 className="font-display text-5xl font-bold italic leading-[0.95] tracking-tight lg:text-7xl">
          {t("home.line1")}
          <br />
          <em className="text-[#ff8a3d]">{t("home.line2")}</em>
        </h1>
        <p className="mt-5 max-w-[34rem] text-sm leading-7 text-white/75">{t("home.copy")}</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link
            to="/replay"
            className="inline-flex h-11 items-center gap-2 rounded-md bg-[#c93a00] px-5 text-sm font-semibold text-white hover:brightness-110"
          >
            <Icon name="play" size={16} />
            {t("home.openReplay")}
          </Link>
          <Link
            to="/library"
            className="inline-flex h-11 items-center gap-2 rounded-md border border-white/25 bg-black/40 px-5 text-sm font-semibold text-white hover:bg-black/60"
          >
            {t("home.browse")}
            <Icon name="arrow" size={14} />
          </Link>
        </div>
        <ul className="mt-7 flex flex-wrap gap-x-5 gap-y-2 text-xs uppercase tracking-wide text-white/70">
          {(["home.trust1", "home.trust2", "home.trust3"] as const).map((k) => (
            <li key={k} className="flex items-center gap-1.5">
              <span className="text-[#ff8a3d]">
                <Icon name="check" size={13} />
              </span>
              {t(k)}
            </li>
          ))}
        </ul>
      </div>
      <p className="absolute bottom-3 right-4 text-[11px] text-white/65">
        {t("home.prototype")} · {t("home.imageNote")}
      </p>
    </section>
  );
}
