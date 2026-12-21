"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../static/js/theme.js"), "utf8");

function boot(storage, dark = false, blocked = false) {
  const handlers = {}, mediaHandlers = {}, windowHandlers = {};
  const root = {dataset:{}};
  const media = {matches:dark, addEventListener:(type,fn)=>mediaHandlers[type]=fn};
  const buttons = ["light","dark"].map(theme=>{
    const button={dataset:{themeValue:theme},attributes:{},callbacks:{},setAttribute(key,value){this.attributes[key]=value},addEventListener(type,fn){this.callbacks[type]=fn}};
    return button;
  });
  const doc = {documentElement:root, querySelectorAll:()=>buttons, addEventListener:(type,fn)=>handlers[type]=fn};
  const win = {matchMedia:()=>media,addEventListener:(type,fn)=>windowHandlers[type]=fn};
  const ls = {getItem:key=>{if(blocked) throw Error("blocked"); return storage[key]??null;},setItem:(key,v)=>{if(blocked) throw Error("blocked");storage[key]=v;}};
  vm.runInNewContext(source,{window:win,document:doc,localStorage:ls});
  handlers.DOMContentLoaded();
  return {root,buttons,media,mediaHandlers,windowHandlers};
}

const memory = {};
let first = boot(memory);
assert.equal(first.root.dataset.theme, "light");
assert.equal(first.buttons[0].attributes["aria-pressed"], "true");
first.buttons[1].callbacks.click();
assert.equal(first.root.dataset.theme, "dark");
assert.equal(memory["plantguard-theme"], "dark");
assert.equal(first.buttons[1].attributes["aria-pressed"], "true");
// Simulate navigation/page reload: persisted dark takes precedence over OS light.
let second = boot(memory, false);
assert.equal(second.root.dataset.theme, "dark");
second.buttons[0].callbacks.click();
assert.equal(second.root.dataset.theme, "light");
assert.equal(memory["plantguard-theme"], "light");
// Sync preference across tabs.
second.windowHandlers.storage({key:"plantguard-theme",newValue:"dark"});
assert.equal(second.root.dataset.theme,"dark");
// Default OS theme and automatic response when no explicit preference exists.
const third = boot({},true);
assert.equal(third.root.dataset.theme,"dark");
third.media.matches=false;
third.mediaHandlers.change();
assert.equal(third.root.dataset.theme,"light");
// Blocked storage still supports toggling within current page.
const fourth = boot({},false,true);
fourth.buttons[1].callbacks.click();
assert.equal(fourth.root.dataset.theme,"dark");
console.log("Theme checks passed: OS default, toggle, saved state, reload, cross-tab sync, system change, blocked storage.");
