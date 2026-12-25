// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { AMBER, EDGE, Face, GREY, INK, Line, PAPER, Sheet, TEAL, Tick, Window, motion } from "./parts";

/** Three columns of tasks. One task goes from the first to the last. */
const Board = () => (
  <>
    {[40, 180, 320].map((x, column) => (
      <g key={x}>
        <Sheet x={x} y={36} w={120} h={250} r={12} />
        <Line x={x + 14} y={52} w={48} fill={column === 2 ? TEAL : INK} opacity={column === 2 ? 1 : 0.5} />
        {(column === 1 ? [128, 178] : [128, 178, 228]).map((y) => (
          <g key={y}>
            <Sheet x={x + 10} y={y} w={100} h={40} r={8} />
            <Line x={x + 20} y={y + 12} w={62} />
            <Line x={x + 20} y={y + 24} w={36} h={6} />
          </g>
        ))}
      </g>
    ))}
    <g {...motion("travel", 0, { a: "0 0", b: "140px 0", c: "280px 0" })}>
      <rect x={50} y={76} width={100} height={42} rx={8} fill={AMBER} />
      <rect x={60} y={88} width={58} height={7} rx={3.5} fill="#7a5410" opacity=".55" />
      <rect x={60} y={101} width={34} height={6} rx={3} fill="#7a5410" opacity=".35" />
    </g>
  </>
);

/** A request on its way from one person to the next. */
const Route = () => (
  <>
    <path d="M86 150H394" stroke={EDGE} strokeWidth="4" />
    <path d="M86 150H394" stroke={TEAL} strokeWidth="4" pathLength={1} {...motion("draw", 0.4)} />
    {[86, 240, 394].map((x, stop) => (
      <g key={x}>
        <Sheet x={x - 52} y={176} w={104} h={54} />
        <Line x={x - 36} y={191} w={66} />
        <Line x={x - 36} y={206} w={stop === 1 ? 50 : 38} h={6} />
        <circle cx={x} cy={150} r="24" fill={PAPER} stroke={EDGE} />
        <Face x={x} y={150} r={18} fill={stop === 0 ? INK : TEAL} />
      </g>
    ))}
    <g {...motion("show", 1.6)}>
      <Tick x={258} y={134} />
    </g>
    <g {...motion("show", 3.6)}>
      <Tick x={412} y={134} />
    </g>
    <g {...motion("travel", 0, { a: "0 0", b: "154px 0", c: "308px 0" })}>
      <path d="M62 56h34l14 14v36a6 6 0 0 1-6 6H62a6 6 0 0 1-6-6V62a6 6 0 0 1 6-6Z" fill={AMBER} />
      <path d="M66 78h30M66 90h22" stroke="#7a5410" strokeOpacity=".5" strokeWidth="5" strokeLinecap="round" />
    </g>
  </>
);

/** Cards with numbers that build up. */
const Charts = () => (
  <>
    <Sheet x={36} y={34} w={250} h={202} r={12} />
    <Line x={54} y={52} w={74} />
    {[64, 96, 52, 118, 84].map((height, bar) => (
      <rect
        key={height}
        x={58 + bar * 44}
        y={216 - height}
        width="28"
        height={height}
        rx="5"
        fill={bar === 3 ? AMBER : TEAL}
        opacity={bar === 3 ? 1 : 0.35 + bar * 0.12}
        {...motion("grow", bar * 0.18)}
      />
    ))}
    <Sheet x={304} y={34} w={140} h={120} r={12} />
    <circle cx={374} cy={94} r="36" fill="none" stroke={GREY} strokeWidth="13" />
    <path
      d="M374 58a36 36 0 1 1-34.2 24.9"
      fill="none"
      stroke={TEAL}
      strokeWidth="13"
      strokeLinecap="round"
      pathLength={1}
      {...motion("draw", 0.6)}
    />
    <Sheet x={304} y={170} w={140} h={66} r={12} />
    <Line x={322} y={186} w={40} h={14} fill={TEAL} {...motion("write", 1)} />
    <Line x={322} y={212} w={84} h={6} />
  </>
);

/** When this happens, and if that is so, do these. */
const Rule = () => (
  <>
    <path d="M150 135h56M274 135c34 0 24-52 58-52M274 135c34 0 24 52 58 52" fill="none" stroke={EDGE} strokeWidth="4" />
    <path d="M150 135h56" fill="none" stroke={TEAL} strokeWidth="4" pathLength={1} {...motion("draw", 0.6)} />
    <path
      d="M274 135c34 0 24-52 58-52"
      fill="none"
      stroke={TEAL}
      strokeWidth="4"
      pathLength={1}
      {...motion("draw", 1.6)}
    />
    <path
      d="M274 135c34 0 24 52 58 52"
      fill="none"
      stroke={TEAL}
      strokeWidth="4"
      pathLength={1}
      {...motion("draw", 1.6)}
    />
    <Sheet x={34} y={98} w={116} h={74} r={12} />
    <path d="M62 116l-12 22h14l-4 18 16-24H62l5-16Z" fill={AMBER} />
    <Line x={86} y={124} w={50} />
    <Line x={86} y={139} w={34} h={6} />
    <path d="M240 97l38 38-38 38-38-38Z" fill={PAPER} stroke={EDGE} />
    <path
      className="pz-check"
      d="M229 135l8 8 15-17"
      fill="none"
      stroke={TEAL}
      strokeWidth="5"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    {[56, 160].map((y, row) => (
      <g key={y}>
        <Sheet x={332} y={y} w={114} h={54} r={12} />
        <Line x={372} y={y + 17} w={56} />
        <Line x={372} y={y + 31} w={36} h={6} />
        <circle cx={354} cy={y + 27} r="10" fill={GREY} />
        <g {...motion("show", 2.4 + row * 0.3)}>
          <Tick x={354} y={y + 27} />
        </g>
      </g>
    ))}
  </>
);

/** A month in which something finds its day. */
const Month = () => (
  <>
    <Sheet x={76} y={30} w={328} h={260} r={14} />
    <path d="M76 44a14 14 0 0 1 14-14h300a14 14 0 0 1 14 14v26H76Z" fill={TEAL} />
    {[132, 348].map((x) => (
      <rect key={x} x={x - 4} y="20" width="8" height="24" rx="4" fill={INK} />
    ))}
    {[0, 1, 2, 3].flatMap((week) =>
      [0, 1, 2, 3, 4, 5, 6].map((day) => (
        <rect
          key={`${week}-${day}`}
          x={90 + day * 44}
          y={84 + week * 46}
          width="36"
          height="38"
          rx="6"
          fill={GREY}
          opacity={day > 4 ? 0.4 : 0.8}
        />
      ))
    )}
    <rect x={134} y={96} width="124" height="14" rx="7" fill={TEAL} opacity=".55" {...motion("write", 0.4)} />
    <rect x={222} y={188} width="80" height="14" rx="7" fill={TEAL} opacity=".8" {...motion("write", 0.8)} />
    <g {...motion("travel", 0, { a: "0 0", b: "88px 46px", c: "132px 46px" })}>
      <rect x={90} y={130} width="36" height="38" rx="8" fill={AMBER} />
      <circle cx={108} cy={149} r="9" fill="none" stroke="#7a5410" strokeWidth="2.5" />
      <path d="M108 144v5l4 3" fill="none" stroke="#7a5410" strokeWidth="2.5" strokeLinecap="round" />
    </g>
  </>
);

/** The organization with its departments, and somebody who joins one. */
const People = () => (
  <>
    <path d="M240 78v28M110 142v-36h260v36M240 106v36" fill="none" stroke={EDGE} strokeWidth="4" />
    <Sheet x={176} y={34} w={128} h={46} r={12} fill={TEAL} stroke="none" />
    <Line x={204} y={53} w={72} h={9} fill={PAPER} />
    {[110, 240, 370].map((x, place) => (
      <g key={x}>
        <Sheet x={x - 54} y={136} w={108} h={98} r={12} />
        <Line x={x - 38} y={152} w={52} />
        <Face x={x - 28} y={190} fill={INK} />
        {place !== 1 && <Face x={x + 4} y={190} fill={INK} />}
        <Line x={x - 38} y={214} w={76} h={6} />
      </g>
    ))}
    <g {...motion("travel", 0, { a: "-196px 34px", b: "-60px 44px", c: "0 0" })}>
      <Face x={244} y={190} fill={AMBER} />
    </g>
    <g {...motion("show", 4.2)}>
      <Tick x={256} y={178} r={7} />
    </g>
  </>
);

/** A form is answered on a phone, and its answers become a chart. */
const Form = () => (
  <>
    <Sheet x={70} y={24} w={150} h={270} r={18} />
    <path d="M70 42a18 18 0 0 1 18-18h114a18 18 0 0 1 18 18v26H70Z" fill={TEAL} />
    <Line x={90} y={44} w={70} h={9} fill={PAPER} />
    <Line x={90} y={88} w={96} />
    {[106, 134, 162].map((y) => (
      <g key={y}>
        <Sheet x={88} y={y} w={114} h={22} r={7} />
        <circle cx={101} cy={y + 11} r="5" fill="none" stroke={INK} strokeWidth="1.6" />
        <Line x={114} y={y + 8} w={y === 134 ? 66 : 48} h={6} />
      </g>
    ))}
    <g {...motion("show", 0.8)}>
      <rect x={88} y={134} width={114} height={22} rx={7} fill="none" stroke={AMBER} strokeWidth="2.5" />
      <circle cx={101} cy={145} r="6" fill={AMBER} />
    </g>
    <Line x={90} y={204} w={72} />
    {[0, 1, 2, 3, 4].map((star) => {
      const path = "M0-9l2.7 5.8 6.3.7-4.7 4.3 1.3 6.2L0 3.9l-5.6 3.1 1.3-6.2L-9-3.5l6.3-.7Z";
      return (
        <g key={star} transform={`translate(${99 + star * 23} 234)`}>
          <path d={path} fill={GREY} />
          {star < 4 && <path d={path} fill={AMBER} {...motion("show", 1.4 + star * 0.12)} />}
        </g>
      );
    })}
    <path d="M232 145h50" stroke={EDGE} strokeWidth="4" strokeLinecap="round" />
    <path d="M232 145h50" stroke={TEAL} strokeWidth="4" strokeLinecap="round" pathLength={1} {...motion("draw", 2.2)} />
    <Sheet x={294} y={62} w={136} h={166} r={12} />
    <Line x={312} y={82} w={62} />
    {[46, 96, 28].map((width, bar) => (
      <g key={width}>
        <Line x={312} y={106 + bar * 38} w={34} h={6} />
        <Line x={312} y={118 + bar * 38} w={100} h={12} />
        <Line
          x={312}
          y={118 + bar * 38}
          w={width}
          h={12}
          fill={bar === 1 ? AMBER : TEAL}
          {...motion("write", 2.8 + bar * 0.2)}
        />
      </g>
    ))}
  </>
);

/** A page that is being written, with a sticky on it. */
const Doc = () => (
  <>
    <Sheet x={112} y={28} w={220} h={260} r={12} />
    <Line x={136} y={54} w={108} h={13} fill={TEAL} {...motion("write", 0)} />
    {[88, 108, 128, 162, 182, 202, 222].map((y, row) => (
      <Line
        key={y}
        x={136}
        y={y}
        w={[172, 160, 96, 172, 148, 166, 80][row] ?? 0}
        {...motion("write", 0.3 + row * 0.22)}
      />
    ))}
    <g {...motion("show", 1.4, { from: "26px -14px" })}>
      <path d="M296 92h92a6 6 0 0 1 6 6v66l-26 26h-72a6 6 0 0 1-6-6V98a6 6 0 0 1 6-6Z" fill={AMBER} />
      <path d="M394 164h-20a6 6 0 0 0-6 6v20Z" fill="#d99a2b" />
      <path
        d="M308 116h66M308 132h52M308 148h34"
        stroke="#7a5410"
        strokeOpacity=".5"
        strokeWidth="6"
        strokeLinecap="round"
      />
    </g>
  </>
);

/** A question, an answer, and what it leads to. */
const Answer = () => (
  <>
    <Sheet x={108} y={24} w={264} h={264} r={14} />
    <g {...motion("show", 0)}>
      <rect x={212} y={44} width="142" height="40" rx="12" fill={TEAL} />
      <Line x={228} y={60} w={104} h={8} fill={PAPER} opacity=".85" />
    </g>
    <path
      d="M136 106l4.5 11.5L152 122l-11.5 4.5L136 138l-4.5-11.5L120 122l11.5-4.5Z"
      fill={AMBER}
      {...motion("show", 0.7)}
    />
    {[116, 134, 152].map((y, row) => (
      <Line key={y} x={164} y={y} w={[176, 160, 98][row] ?? 0} {...motion("write", 1 + row * 0.35)} />
    ))}
    <g {...motion("show", 2.4)}>
      <Sheet x={164} y={176} w={176} h={64} />
      <rect x={176} y={188} width="40" height="40" rx="8" fill={TEAL} opacity=".2" />
      <Line x={228} y={196} w={88} />
      <Line x={228} y={212} w={60} h={6} />
    </g>
  </>
);

/** A message that goes out and arrives. */
const Mail = () => (
  <>
    <path
      d="M96 196C160 60 320 60 384 156"
      fill="none"
      stroke={EDGE}
      strokeWidth="4"
      strokeDasharray="2 12"
      strokeLinecap="round"
    />
    <Sheet x={44} y={178} w={104} h={66} r={12} />
    {[196, 220].map((y) => (
      <g key={y}>
        <circle cx={64} cy={y + 3} r="4" fill={TEAL} />
        <Line x={76} y={y} w={56} />
      </g>
    ))}
    <Sheet x={332} y={160} w={104} h={84} r={12} />
    <path d="M332 204h26l10 14h32l10-14h26v28a12 12 0 0 1-12 12h-80a12 12 0 0 1-12-12Z" fill={GREY} />
    <g {...motion("travel", 0, { a: "-126px 60px", b: "0 -36px", c: "114px 34px" })}>
      <rect x={222} y={122} width="96" height="64" rx="9" fill={AMBER} />
      <path
        d="M227 128l43 33 43-33"
        fill="none"
        stroke="#7a5410"
        strokeOpacity=".6"
        strokeWidth="5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </g>
    <g {...motion("show", 4.2)}>
      <circle cx={436} cy={160} r="13" fill="var(--bg-danger-primary)" />
      <Line x={433} y={153} w={6} h={14} fill={PAPER} />
    </g>
  </>
);

/** A door that opens for who has the key. */
const Key = () => (
  <>
    <Sheet x={130} y={34} w={220} h={202} r={16} />
    <path d="M240 58l62 22v44c0 42-26 72-62 86-36-14-62-44-62-86V80Z" fill={TEAL} opacity=".16" />
    <path
      d="M240 58l62 22v44c0 42-26 72-62 86-36-14-62-44-62-86V80Z"
      fill="none"
      stroke={TEAL}
      strokeWidth="6"
      strokeLinejoin="round"
      pathLength={1}
      {...motion("draw", 1.4)}
    />
    <g {...motion("travel", 0, { a: "-150px 40px", b: "-26px 0", c: "0 0" })}>
      <circle cx={222} cy={132} r="17" fill="none" stroke={AMBER} strokeWidth="11" />
      <path d="M240 132h46M266 132v14M280 132v10" stroke={AMBER} strokeWidth="11" strokeLinecap="round" />
    </g>
  </>
);

/** Every night a copy goes from the server to a second place. */
const Copies = () => (
  <>
    <path d="M182 136h116" stroke={EDGE} strokeWidth="4" strokeDasharray="2 12" strokeLinecap="round" />
    {[66, 114, 162].map((y) => (
      <g key={y}>
        <Sheet x={56} y={y} w={124} h={42} />
        <circle cx={78} cy={y + 21} r="5" fill={TEAL} />
        <Line x={94} y={y + 18} w={66} />
      </g>
    ))}
    <path d="M300 92v92c0 11 28 20 62 20s62-9 62-20V92" fill={PAPER} stroke={EDGE} />
    <ellipse cx={362} cy={92} rx="62" ry="20" fill={GREY} />
    {[122, 152].map((y, row) => (
      <path
        key={y}
        d={`M300 ${y}c0 11 28 20 62 20s62-9 62-20`}
        fill="none"
        stroke={TEAL}
        strokeWidth="4"
        pathLength={1}
        {...motion("draw", 2.6 + row * 0.5)}
      />
    ))}
    <g {...motion("travel", 0, { a: "0 0", b: "116px 0", c: "214px -44px" })}>
      <rect x={126} y={114} width="44" height="44" rx="8" fill={AMBER} />
      <path
        className="pz-check"
        d="M138 136l7 7 13-14"
        fill="none"
        stroke="#7a5410"
        strokeWidth="5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </g>
  </>
);

/** The app, with something to find in it. */
const Search = () => (
  <Window>
    <Sheet x={176} y={66} w={220} h={36} r={18} stroke={TEAL} strokeWidth="2" />
    <Line x={214} y={81} w={92} fill={INK} {...motion("write", 0.2)} />
    {[122, 162, 202].map((y, row) => (
      <g key={y} {...motion("show", 1 + row * 0.3)}>
        <Sheet x={176} y={y} w={220} h={32} r={8} />
        <rect x={186} y={y + 9} width="14" height="14" rx="4" fill={TEAL} opacity=".35" />
        <Line x={212} y={y + 13} w={[130, 96, 116][row] ?? 0} />
      </g>
    ))}
    <g {...motion("travel", 0, { a: "0 0", b: "0 0", c: "176px 56px" })}>
      <circle cx={194} cy={83} r="8" fill="none" stroke={AMBER} strokeWidth="5" />
      <path d="M200 89l7 7" stroke={AMBER} strokeWidth="5" strokeLinecap="round" />
    </g>
  </Window>
);

/** Everybody's own look and settings. */
const Settings = () => (
  <>
    <Sheet x={92} y={40} w={296} h={190} r={14} />
    <Face x={136} y={82} r={22} />
    <Line x={174} y={70} w={112} h={9} />
    <Line x={174} y={88} w={72} h={6} />
    {[128, 162, 196].map((y, row) => (
      <g key={y}>
        <Line x={116} y={y + 4} w={[120, 92, 136][row] ?? 0} />
        <rect
          x={320}
          y={y - 2}
          width="42"
          height="20"
          rx="10"
          fill={row === 1 ? GREY : TEAL}
          opacity={row === 1 ? 1 : 0.8}
        />
        {row !== 1 && <circle cx={352} cy={y + 8} r="7" fill={PAPER} />}
      </g>
    ))}
    <rect x={320} y={160} width="42" height="20" rx="10" fill={TEAL} {...motion("show", 2, { from: "0 0" })} />
    <g {...motion("travel", 0, { a: "0 0", b: "20px 0", c: "20px 0" })}>
      <circle cx={332} cy={170} r="8" fill={AMBER} />
    </g>
  </>
);

/** What an article can name as its picture. */
export const DRAWINGS = {
  board: Board,
  route: Route,
  charts: Charts,
  rule: Rule,
  form: Form,
  month: Month,
  people: People,
  doc: Doc,
  answer: Answer,
  mail: Mail,
  key: Key,
  copies: Copies,
  search: Search,
  settings: Settings,
} satisfies Record<string, () => ReactNode>;

export type TDrawing = keyof typeof DRAWINGS;
