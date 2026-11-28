// resuMe SW/manifest contracts. Run from extension/test: node --test sw-contract.test.mjs
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert';
const sw = readFileSync(new URL('../background.js', import.meta.url), 'utf8');
const content = readFileSync(new URL('../content.js', import.meta.url), 'utf8');
const man = JSON.parse(readFileSync(new URL('../manifest.json', import.meta.url), 'utf8'));

test('manifest pede nativeMessaging (sendNativeMessage falha sem isso)', () => {
  assert.ok(man.permissions.includes('nativeMessaging'));
});
test('SW garante backend no onInstalled e onStartup (fire-and-forget)', () => {
  assert.match(sw, /chrome\.runtime\.onInstalled\.addListener/);
  assert.match(sw, /chrome\.runtime\.onStartup\.addListener/);
  assert.match(sw, /sendNativeMessage\(\s*["']com\.resume\.host["']/);
});
test('conteudo nao chama o backend direto; o SW faz o fetch', () => {
  assert.doesNotMatch(content, /fetch\(BACKEND/);
  assert.match(content, /resume-adapt/);
  assert.match(sw, /resume-adapt/);
});

test('target_context do onboarding viaja na mensagem resume-adapt', () => {
  assert.match(content, /chrome\.storage\.local\.get\(\s*["']resume_target_context["']\s*\)/);
  const at = content.indexOf('async function postAdapt');
  assert.ok(at >= 0, 'postAdapt missing');
  assert.match(content.slice(at, at + 1000), /target_context:\s*targetContext/);
  // O SW repassa o corpo inteiro, sem montar payload paralelo.
  assert.match(sw, /body:\s*JSON\.stringify\(msg\.body\)/);
});
