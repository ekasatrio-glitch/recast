"""Synthetic packets only. Exercise the actual inline script when Node is available."""

from base64 import b64encode
from hashlib import sha256
import json
import re
import shutil
import subprocess
import unittest

from tools.pilot_form import render_form


def sample(n):
    text = f"Urutan ke-{n}. </script><img src=x onerror=alert(1)> & “kadar”\n\u2028"
    return {"id": f"id-{n}", "packet": "1", "pair_hash": f"hash-{n}", "draft": f"Draf {n}.",
            "original": text, "author_text": text, "section_hint": "Hasil", "role_hint": "",
            "reviewer": "", "section": "", "role": "", "meaning": None, "terminology": None,
            "needs_edit": None, "critical": None, "approve": None, "reason": ""}


class PilotFormTest(unittest.TestCase):
    def setUp(self):
        self.rows = [sample(1), dict(sample(2), author_text="Tulisan penulis.", original="Draf 2.")]
        self.page = render_form(self.rows, provisional=True)
        self.data, self.script = re.findall(r"<script[^>]*>(.*?)</script>", self.page, re.S)

    def test_private_offline_page_escapes_text_and_pins_executable_script(self):
        self.assertEqual(json.loads(self.data), self.rows)
        self.assertNotRegex(self.data, "[<>&]")
        digest = b64encode(sha256(self.script.encode()).digest()).decode("ascii")
        self.assertIn(f"default-src 'none'; script-src 'sha256-{digest}'", self.page)
        for unsafe in ("<img", "innerHTML", "localStorage", "sessionStorage", "fetch(", "http:", "https:"):
            self.assertNotIn(unsafe, self.page)
        self.assertIn("Label asli", self.page)
        self.assertIn("tidak digunakan untuk pelatihan", self.page)
        self.assertNotIn("Telaah sementara", render_form(self.rows, provisional=False))

    def test_reject_empty_mixed_duplicate_prefilled_or_extra_data(self):
        row = sample(1)
        for rows in ([], [row, row], [row, dict(sample(2), packet="2")], [dict(row, approve=False)],
                     [dict(row, doc="privat")], [dict(row, packet=1)], [dict(row, role_hint=None)]):
            with self.assertRaises(ValueError):
                render_form(rows, provisional=True)

    @unittest.skipUnless(shutil.which("node"), "Node.js diperlukan untuk menjalankan JavaScript formulir.")
    def test_review_and_restore_in_browser_script(self):
        # Keep the DOM stub limited to the controls present in the generated document.
        ids = re.findall(r' id="(\w+)"', self.page)
        setup = "const ids = " + json.dumps(ids) + ", payload = " + json.dumps(self.data) + ";\n"
        result = subprocess.run(["node"], input=setup + _DOM + self.script + _CHECKS,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)


_DOM = r"""
const assert = require("node:assert/strict");
let downloadLink;
class Element {
  append() {}
  add() {}
  focus() {}
  setAttribute() {}
  remove() {}
  click() { downloadLink = this; }
}
const elements = Object.fromEntries(ids.map(id => [id, new Element()]));
elements.packet.textContent = payload;
const document = {getElementById:id => elements[id], createElement:() => new Element(), body:new Element()};
const window = {addEventListener() {}};
const Option = Element;
const setTimeout = () => {};
URL.createObjectURL = blob => blob;
"""


_CHECKS = r"""
async function check() {
  const original = JSON.parse(payload);
  const type = (key, value) => { el(key).value = value; el(key).oninput(); };
  const choose = (key, value) => choices[key].find(c => c.value === value).input.onchange();
  assert.equal(el("author_text").textContent, original[0].author_text);
  assert.ok(el("edited").hidden && el("finish").disabled && el("prev").disabled);
  assert.ok(Object.values(choices).flat().every(c => !c.input.checked));
  assert.equal(el("section").value, "");
  type("reviewer", "R01");
  type("section", "Hasil");
  type("role", "tidak diketahui");
  type("reason", "Makna dan istilah tetap sama.");
  choose("meaning", "intact");
  choose("terminology", "correct");
  choose("needs_edit", true);
  choose("critical", false);
  choose("approve", true);
  assert.equal(el("meter").value, 1);
  el("save").onclick();
  assert.equal(downloadLink.download, "pilot-progress-1.jsonl");
  const progress = await downloadLink.href.text();
  const partial = restore(progress, original);
  assert.equal(partial[1].reviewer, "R01");
  assert.deepEqual(partial[1], {...original[1], reviewer:"R01"});
  assert.deepEqual(restore(jsonl([...partial].reverse()), original), partial);
  const head = partial[0];
  for (const patch of [{approve:1}, {meaning:"changed"}, {meaning:"uncertain"}, {terminology:"review"},
      {critical:true, approve:false}, {terminology:"wrong"}, {needs_edit:"true"}, {meaning:"other"}]) {
    assert.ok(!complete({...head, ...patch}));
    assert.throws(() => restore(jsonl([{...head, ...patch}, partial[1]]), original));
  }
  for (const patch of [{reviewer:" "}, {reason:"  "}, {reason:"a\nb"}, {role:""}, {role:"a\tb"}, {section:"a".repeat(201)},
                       {reviewer:"a".repeat(65)}, {role:"a".repeat(201)}, {reason:"a".repeat(1001)}])
    assert.ok(!complete({...head, ...patch}));
  for (const patch of [{packet:"2"}, {pair_hash:"x"}, {extra:"x"}, {draft:"x"}, {original:"x"},
                       {author_text:"x"}, {section_hint:"x"}, {role_hint:"x"}, {reviewer:"R02"}])
    assert.throws(() => restore(jsonl([{...head, ...patch}, partial[1]]), original));
  for (const bad of [jsonl([head]), jsonl([head, head]), "null\n", "invalid\n", ""])
    assert.throws(() => restore(bad, original));
  choose("meaning", "changed");
  assert.equal(rows[0].approve, null);
  choose("critical", true);
  choose("approve", false);
  assert.ok(complete(rows[0]));
  choose("meaning", "intact");
  assert.equal(rows[0].critical, null);
  const open = async text => {
    el("file").files = [{arrayBuffer: async () => new TextEncoder().encode(text)}];
    await el("file").onchange();
  };
  await open("invalid");
  assert.ok(el("error").textContent);
  assert.equal(rows[0].critical, null);
  globalThis.confirm = () => true;
  await open(progress);
  assert.deepEqual(rows, partial);
  assert.equal(index, 1);
  assert.ok(!el("edited").hidden && !el("same").hidden && el("next").disabled);
  el("prev").onclick();
  el("pending").onclick();
  assert.equal(index, 1);
  for (const k of ["section", "role", "reason"]) type(k, head[k]);
  for (const k of ["meaning", "terminology", "needs_edit", "critical"]) choose(k, head[k]);
  assert.ok(choices.approve[0].input.disabled);
  assert.ok(!complete({...rows[1], approve:true}));
  choose("needs_edit", false);
  choose("approve", true);
  assert.ok(!el("finish").disabled && el("pending").disabled);
  el("finish").onclick();
  assert.equal(downloadLink.download, "pilot-answer-1.jsonl");
  const answers = await downloadLink.href.text();
  assert.deepEqual(restore(answers, original), rows);
  await open(answers);
  assert.equal(el("meter").value, 2);
}
check().catch(e => { console.error(e); process.exitCode = 1; });
"""
