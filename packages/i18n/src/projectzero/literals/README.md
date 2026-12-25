# Texts that stand in the code

Plane has more than a thousand English texts in its components instead of in a catalogue. Changing each of those files would turn every new release into a conflict. So the files stay as they are, and `plugin.ts` changes them while Vite builds an app: `<b>Save</b>` becomes `<b>{literal("Save")}</b>`. This also covers the compiled files of the packages and of Plane's component library. New components of ours use `t()` and need none of this. While developing, the few texts of the component library stay in English, because Vite prepares that library by itself.

| File              | What it holds                                                                                                     |
| ----------------- | ----------------------------------------------------------------------------------------------------------------- |
| `en.json`         | The text in the code, and what an English page shows for it. The two may differ, and it may hold a plural         |
| `ar.json`         | The text in the code, and its Arabic                                                                              |
| `places.json`     | Files and folders where a string is a text although its form does not tell, and where a second translation counts |
| `exceptions.json` | What stays in English, each with its reason                                                                       |
| `scan.ts`         | Finds the texts of a file                                                                                         |
| `plugin.ts`       | Changes the files                                                                                                 |
| `literal.ts`      | Gives a text in the language of the page. The page loads only that language                                       |

**Keys.** A key is the text as the code has it, on one line, without the spaces around it. Values are `{1}`, `{2}` and so on, in the order of the code. The two languages use the same values, in any order. What one leaves out, the other leaves out too. A value can make a plural: `{1, plural, one {يوم واحد} two {يومان} few {# أيام} many {# يومًا} other {# يوم}}`.

**One text, two translations.** `Code|editor` is the text `Code` in the places that `places.json` names for this key. Everywhere else the key `Code` counts.

**After a change** in a component of Plane, or with a new release, run the check from `packages/i18n`. It needs the installed packages:

```bash
node_modules/.bin/tsx ../../apps/web/projectzero/i18n/check.ts
```

It names each text that no catalogue has, each entry, place and exception that nothing needs any more, and each missing Arabic text.

1. A text that people read: add it to `en.json` and `ar.json`. The check still names it when its form does not tell that it is a text, for example a plain `name`. Then add its file to `places.json`, but only when nothing compares, stores or sends that string. The check notices a comparison in the same file, and nothing more.
2. Nobody reads it: add it to `exceptions.json`. `files` is for screens that nobody can open, `texts` for a text that is the same in both languages, `data` for a string that only looks like a text, and `built` for an entry whose text the code puts together.
3. Pieces such as `added ` + `this work item` that give bad Arabic: change the component, with `useTranslation`, a marker and a row in `scripts/projectzero/PATCHES.md`.

Then build the package again (`pnpm --filter @plane/i18n build`) and start the dev server again: it reads these files once.
