# SPDX-License-Identifier: AGPL-3.0-only
# Writes each value of a JSON text on a line of its own, as its path, a tab and the value: assets.0.name	a.tar.gz
# A server has awk, but not always a program that reads JSON. A text that is not JSON ends with 1. Line breaks and other
# escaped characters in a value stay as they are written, so that a value is always one line.
{ text = text $0 "\n" }
END {
  at = 1
  value("")
  space()
  if (at <= length(text)) wrong()
  printf "%s", out
}
function wrong() { print "This is not JSON." > "/dev/stderr"; out = ""; exit 1 }
function space() { while (at <= length(text) && index(" \t\r\n", substr(text, at, 1))) at++ }
function string(    start, sign) {
  if (substr(text, at, 1) != "\"") wrong()
  start = ++at
  while ((sign = substr(text, at, 1)) != "\"") {
    if (sign == "" || sign == "\n") wrong()
    at += (sign == "\\") ? 2 : 1
  }
  return substr(text, start, at++ - start)
}
function value(path,    sign, name, count, start) {
  space()
  sign = substr(text, at, 1)
  if (sign == "{" || sign == "[") {
    at++
    space()
    if (substr(text, at, 1) == (sign == "{" ? "}" : "]")) { at++; return }
    for (;;) {
      space()
      if (sign == "{") {
        name = string()
        space()
        if (substr(text, at++, 1) != ":") wrong()
      } else name = count++ + 0
      value(path == "" ? name : path "." name)
      space()
      start = substr(text, at++, 1)
      if (start == (sign == "{" ? "}" : "]")) return
      if (start != ",") wrong()
    }
  }
  if (sign == "\"") { out = out path "\t" string() "\n"; return }
  start = at
  while (at <= length(text) && !index(" \t\r\n,]}", substr(text, at, 1))) at++
  name = substr(text, start, at - start)
  if (name !~ /^(true|false|null|-?[0-9][0-9.eE+-]*)$/) wrong()
  out = out path "\t" name "\n"
}
