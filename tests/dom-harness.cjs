class Element {
  constructor(tag='div') { this.tagName=tag; this.children=[]; this.value=''; this.textContent=''; this.disabled=false; this.hidden=false; this.dataset={}; this.attrs={}; this.events={}; this.parts=new Map(); this.className=''; this.classList={add(){},remove(){},toggle(){}}; }
  set innerHTML(value) { this.html=value; this.children=[]; this.value=''; }
  get innerHTML() { return this.html || ''; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children=children; }
  setAttribute(key,value) { this.attrs[key]=String(value); }
  removeAttribute(key) { delete this.attrs[key]; }
  addEventListener(type,fn) { this.events[type]=fn; }
  querySelector(key) { if(!this.parts.has(key)) this.parts.set(key,new Element()); return this.parts.get(key); }
  querySelectorAll() { return []; }
  focus() { this.focused=true; }
  scrollIntoView() { this.scrolled=true; }
  fire(type) { return this.events[type]?.({preventDefault(){}}); }
}

module.exports = {Element};
