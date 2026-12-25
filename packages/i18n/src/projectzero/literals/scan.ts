// SPDX-License-Identifier: AGPL-3.0-only

/** A text in the code, in a place where a person can read it. */
export type TPlace = {
  /** As the catalogue has it: trimmed, with {1}, {2} and so on for its values. */
  text: string;
  /** The spaces around it. They stay in the code, so that one entry serves every place. */
  before: string;
  after: string;
  start: number;
  end: number;
  /** The expressions whose values are in the text. */
  values: { start: number; end: number }[];
  /** `tag`: between tags. `shown`: what it is given to says that people read it, such as `title`. `name`: a `name` can
   *  be for people or for the code. `maybe`: any other string. `said`: the code itself hands it to `literal`. */
  kind: "tag" | "shown" | "name" | "maybe" | "said";
  /** Between tags and in an attribute without braces a call needs braces. */
  bare: boolean;
  /** Read while the file is loaded, when the language is not known yet. */
  early: boolean;
  /** The property of an early text. It becomes a getter and is read when the page is drawn. */
  property?: { start: number; name: string; value: number; end: number } | undefined;
  /** For words and values side by side between tags, such as `{days} days`: the same as single texts. */
  pieces?: TPlace[];
};

export type TScan = {
  places: TPlace[];
  /** Strings that the code compares something with. */
  compared: Set<string>;
};

/** A node of the parser's tree (ESTree with TypeScript and JSX). */
export type TNode = { type: string; start: number; end: number; [key: string]: unknown };
/** The parser of Vite, which the caller brings: this package does not depend on Vite. */
export type TParse = (code: string, file: string) => TNode;

type TSlot = TPlace["kind"] | "never";
type TContext = { slot: TSlot; early: boolean; property?: TPlace["property"] };

const SHOWN =
  /^(aria-?(label|description|valuetext|roledescription|placeholder)|alt|error|required|note|info|fallback|loading|success|primary|secondary|(.*[a-z])?(label|title|message|description|heading|header|text|tooltip|placeholder|hint|subtitle|caption|content))$/i;
const NEVER =
  /^(data-.*|(.*[a-z])?(classname|class|classnames|style|styles|id|key|href|src|url|type|variant|size|color|path|slug|testid|format)|d|viewbox|to|as|rel|target|method|value|unit|displayname)$/i;
/** Functions whose words are not for people, or that look them up in a catalogue. */
const SILENT =
  /^(console|logger|cn|clsx|cva|twMerge|require|t|invariant|\w*Error|format|querySelector(All)?|(get|set|remove)Item|(add|remove)EventListener|createElement|Symbol|RegExp)$/;
const TRANSLATE = /^(literal|translateLiteral)$/;
const WRAPPED = /^(ParenthesizedExpression|TSAsExpression|TSSatisfiesExpression|TSNonNullExpression|TSTypeAssertion)$/;
const STATEMENTS = /^(If|Block|Switch|Try|For|ForOf|ForIn|While|DoWhile|Labeled)Statement$|^CatchClause$/;
const SILENT_TAGS = /^(style|script|code|kbd)$/;
const ENTITIES: Record<string, string> = {
  amp: "&",
  lt: "<",
  gt: ">",
  quot: '"',
  apos: "'",
  nbsp: "\u00A0",
  lsquo: "‘",
  rsquo: "’",
  ldquo: "“",
  rdquo: "”",
  hellip: "…",
  middot: "·",
  bull: "•",
  times: "×",
  darr: "↓",
};

const decoded = (text: string) =>
  text.replace(/&(?:#(\d+)|#x([\da-f]+)|(\w+));/gi, (all, decimal?: string, hex?: string, name?: string) =>
    name ? (ENTITIES[name] ?? all) : String.fromCodePoint(decimal ? Number(decimal) : parseInt(hex!, 16))
  );

/** What React makes of the lines and spaces between two tags. */
const betweenTags = (raw: string) =>
  raw
    .split(/\r?\n/)
    .map((line, i, { length }) => {
      const start = i ? line.replace(/^[ \t]+/, "") : line;
      return i < length - 1 ? start.replace(/[ \t]+$/, "") : start;
    })
    .filter(Boolean)
    .join(" ");

const isNode = (value: unknown): value is TNode => typeof (value as TNode | null)?.type === "string";
const unwrapped = (node: TNode): TNode => (WRAPPED.test(node.type) ? unwrapped(node.expression as TNode) : node);

function nameOf(node: TNode): string {
  if (node.type === "Identifier" || node.type === "JSXIdentifier") return node.name as string;
  if (node.type === "Literal") return String(node.value);
  return node.type === "MemberExpression" && !node.computed ? nameOf(node.property as TNode) : "";
}

function slotOf(name: string): TSlot {
  if (name === "children") return "tag";
  if (name === "name") return "name";
  return NEVER.test(name) ? "never" : SHOWN.test(name) ? "shown" : "maybe";
}

/** Whether an expression can give an element, which has no place inside a string. */
function givesElement(value: unknown): boolean {
  if (Array.isArray(value)) return value.some(givesElement);
  if (!isNode(value)) return false;
  if (/^JSX(Element|Fragment)$/.test(value.type)) return true;
  if (value.type === "CallExpression" && /^(jsxs?|createElement)$/.test(nameOf(value.callee as TNode))) return true;
  return Object.values(value).some(givesElement);
}

/** `"a " + b + " c"` and `a ${b} c` are the same text with a value in it. */
function pieces(node: TNode): (string | TNode)[] {
  const inside = unwrapped(node);
  if (inside.type === "Literal" && typeof inside.value === "string") return [inside.value];
  if (inside.type === "TemplateLiteral") {
    const values = inside.expressions as TNode[];
    return (inside.quasis as { value: { cooked: string } }[]).flatMap(({ value }, i) =>
      values[i] ? [value.cooked, values[i]] : [value.cooked]
    );
  }
  if (inside.type === "BinaryExpression" && inside.operator === "+") {
    const parts = [...pieces(inside.left as TNode), ...pieces(inside.right as TNode)];
    // A sum of two numbers is one value.
    if (parts.some((part) => typeof part === "string")) return parts;
  }
  return [node];
}

/** Finds the texts of a file. The same rules serve our sources and the compiled files of the packages. */
export function scan(code: string, file: string, parse: TParse): TScan {
  const places: TPlace[] = [];
  const compared = new Set<string>();

  function add(node: TNode, text: string, values: TNode[], { slot, early, property }: TContext, bare = false) {
    const trimmed = text.trim();
    if (slot === "never" || !/[\p{L}?,;]/u.test(trimmed)) return;
    const at = text.indexOf(trimmed);
    places.push({
      text: trimmed.replace(/\s+/g, " "),
      before: text.slice(0, at),
      after: text.slice(at + trimmed.length),
      start: node.start,
      end: node.end,
      values: values.map(({ start, end }) => ({ start, end })),
      kind: slot,
      bare,
      early,
      property,
    });
  }

  /** Children, one by one, and neighbours without an element between them once more as one text with values. */
  function visitChildren(nodes: TNode[], context: TContext) {
    let run: TNode[] = [];
    const close = () => {
      const from = places.length;
      visitAll(run, context);
      const parts = run.flatMap((node): (string | TNode)[] => {
        if (node.type === "JSXText") return [decoded(betweenTags(node.raw as string))];
        const value = node.type === "JSXExpressionContainer" ? (node.expression as TNode) : node;
        return value.type === "Literal" && typeof value.value === "string" ? [value.value] : [value];
      });
      const values = parts.filter(isNode);
      if (context.slot === "tag" && parts.length > 1 && parts.some((part) => !isNode(part) && /\p{L}/u.test(part))) {
        const single = places.splice(from);
        let count = 0;
        const text = parts.map((part) => (isNode(part) ? `{${++count}}` : part)).join("");
        const span = { type: "Run", start: run[0].start, end: run.at(-1)!.end };
        add(span, text, values, context, run[0].type.startsWith("JSX"));
        places.at(-1)!.pieces = single;
      }
      run = [];
    };
    for (const node of nodes) {
      const inside = node.type === "JSXExpressionContainer" ? (node.expression as TNode) : node;
      if (inside.type === "JSXEmptyExpression") continue;
      if (inside.type === "SpreadElement" || givesElement(inside)) {
        close();
        visit(node, context);
      } else run.push(node);
    }
    close();
  }

  function visitAll(nodes: unknown, context: TContext) {
    if (Array.isArray(nodes)) for (const node of nodes) visitAll(node, context);
    else if (isNode(nodes)) visit(nodes, context);
  }

  function visitInside(node: TNode, context: TContext) {
    for (const [key, value] of Object.entries(node)) if (key !== "type") visitAll(value, context);
  }

  function visit(node: TNode, context: TContext): void {
    const { slot, early } = context;
    const afresh: TContext = { slot: "maybe", early };
    const never: TContext = { slot: "never", early };
    if (WRAPPED.test(node.type)) return visit(node.expression as TNode, context);
    if (/^(TS|Import|ExportAll)/.test(node.type)) return;
    if (STATEMENTS.test(node.type)) return visitInside(node, context);
    switch (node.type) {
      case "Literal":
        if (typeof node.value === "string") add(node, node.value, [], context);
        return;
      case "TemplateLiteral":
      case "BinaryExpression": {
        if (node.type === "BinaryExpression" && node.operator !== "+") {
          for (const side of [node.left, node.right] as TNode[]) {
            const { type, value } = unwrapped(side);
            if (type === "Literal" && typeof value === "string") compared.add(value);
          }
          return visitInside(node, never);
        }
        const parts = pieces(node);
        const values = parts.filter(isNode);
        if (values.length === parts.length) return visitInside(node, never);
        let count = 0;
        add(node, parts.map((part) => (isNode(part) ? `{${++count}}` : part)).join(""), values, context);
        // What a shown text holds is shown with it.
        const inside: TContext = { slot: /^(tag|shown)$/.test(slot) ? "shown" : "maybe", early };
        return visitAll(values, slot === "never" ? never : inside);
      }
      case "ConditionalExpression":
        visit(node.test as TNode, never);
        return visitAll([node.consequent, node.alternate], context);
      case "LogicalExpression":
        visit(node.left as TNode, node.operator === "&&" ? never : context);
        return visit(node.right as TNode, context);
      case "JSXElement": {
        const { name, attributes } = node.openingElement as TNode;
        visitAll(attributes, afresh);
        const silent = SILENT_TAGS.test(nameOf(name as TNode));
        return visitChildren(node.children as TNode[], silent ? never : { slot: "tag", early });
      }
      case "JSXFragment":
        return visitChildren(node.children as TNode[], { slot: "tag", early });
      case "JSXText":
        return add(node, decoded(betweenTags(node.raw as string)), [], context, true);
      case "JSXAttribute": {
        const value = node.value as TNode | null;
        const slotOfName = slotOf(nameOf(node.name as TNode));
        // The `name` of an input is for the form.
        const own: TContext = { slot: slotOfName === "name" ? "never" : slotOfName, early };
        if (value?.type === "Literal") return add(value, decoded(value.value as string), [], own, true);
        return value ? visit(value, own) : undefined;
      }
      case "Property": {
        const [key, value] = [node.key as TNode, node.value as TNode];
        if (node.computed) visit(key, never);
        if (node.shorthand) return visit(value, afresh);
        const name = node.computed ? "" : nameOf(key);
        const property = { start: node.start, name: code.slice(key.start, key.end), value: value.start, end: node.end };
        return visit(value, { slot: slotOf(name), early, property: early && name ? property : undefined });
      }
      case "ArrayExpression":
        // The list of children in compiled JSX.
        if (slot === "tag") return visitChildren((node.elements as (TNode | null)[]).filter(isNode), context);
        return visitAll(node.elements, slot === "never" ? never : afresh);
      case "AssignmentPattern":
      case "AssignmentExpression":
        visit(node.left as TNode, never);
        return visit(node.right as TNode, { slot: slotOf(nameOf(node.left as TNode)), early });
      case "VariableDeclarator":
        visit(node.id as TNode, afresh);
        return node.init ? visit(node.init as TNode, { slot: slotOf(nameOf(node.id as TNode)), early }) : undefined;
      case "PropertyDefinition":
        return node.value
          ? visit(node.value as TNode, { slot: slotOf(nameOf(node.key as TNode)), early: early && !!node.static })
          : undefined;
      case "FunctionDeclaration":
      case "FunctionExpression":
      case "ArrowFunctionExpression":
        visitAll(node.params, { slot: "maybe", early: false });
        // What a function gives back is read where the function is.
        return visitAll(node.body, {
          slot: slot === "never" || node.type === "FunctionDeclaration" ? "maybe" : slot,
          early: false,
        });
      case "JSXExpressionContainer":
      case "ReturnStatement":
        return visitInside(node, context);
      case "SwitchCase": {
        const { type, value } = (node.test ?? {}) as TNode;
        if (type === "Literal" && typeof value === "string") compared.add(value);
        return visitAll(node.consequent, context);
      }
      case "MemberExpression":
        visit(node.object as TNode, never);
        return node.computed ? visit(node.property as TNode, never) : undefined;
      case "CallExpression":
      case "NewExpression": {
        const callee = node.callee as TNode;
        const names = [nameOf(callee), callee.type === "MemberExpression" ? nameOf(callee.object as TNode) : ""];
        visit(callee, never);
        if (TRANSLATE.test(names[0])) return visitAll(node.arguments, { slot: "said", early });
        return visitAll(node.arguments, names.some((name) => SILENT.test(name)) ? never : afresh);
      }
      case "TaggedTemplateExpression":
        return visit(node.quasi as TNode, never);
      case "ExpressionStatement":
        return node.directive ? undefined : visit(node.expression as TNode, afresh);
      default:
        return visitInside(node, afresh);
    }
  }

  visit(parse(code, file), { slot: "maybe", early: true });
  return { places, compared };
}

/** The words of a text as the catalogue can have them: a run as a whole where `isKnown`, else piece by piece. */
export function chosen(places: TPlace[], isKnown: (place: TPlace) => boolean): TPlace[] {
  return places.flatMap((place) => {
    if (!place.pieces) return [place];
    if (!isKnown(place)) return place.pieces;
    const inValue = ({ start, end }: TPlace) => place.values.some((value) => start >= value.start && end <= value.end);
    return [place, ...place.pieces.filter(inValue)];
  });
}

const isClass = (word: string) => /^-?[a-z]+(-[\w[\]./%]+)+$|:/.test(word);

/** Whether this is written for people, as far as its form can tell. */
export function isWords({ text, kind }: Pick<TPlace, "text" | "kind">): boolean {
  const words = text
    .replace(/^(\{\d\}[^\p{L}{]*)+/u, "")
    .replace(/\{\d\}/g, " ")
    .trim();
  if (!/[A-Za-z]{2}/.test(words)) return false;
  if (kind === "tag" || kind === "said") return true;
  // One small word tells nothing, but "4 more" does.
  if (kind === "shown" && /^\{\d\} [a-z]+$/.test(text)) return true;
  // An address, or a key such as `project.name`.
  if (/^(https?:|mailto:|\/|#|\.|--|\w+:\w)/.test(words) || /^[\w-]+([./_:][\w-]+)+$/.test(words)) return false;
  const each = words.split(/\s+/);
  if (kind !== "maybe")
    return !each.every(isClass) && (each.length > 1 || /^[A-Z][a-z]+(-[a-z]+)?[.?!:…]*$/.test(words));
  if (!/[A-Z.?!,…]/.test(words) && each.some(isClass)) return false;
  return /^[A-Z][a-z']*[ ,]/.test(words) || /^(\d+ )?[a-z][a-z']*( [a-z][a-z']*)+[.?!:…]*$/.test(words);
}
