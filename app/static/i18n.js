(function(root){
  'use strict';
  function createTranslator(catalog) {
    const escape=value=>value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
    const patterns=Object.entries(catalog).filter(([key])=>/\{\d+\}/.test(key) && key.replace(/\{\d+\}/g,'').replace(/[^a-zA-Z]/g,'').length>=4).map(([key,value])=>{
      const ids=[];let cursor=0,source='';
      for(const match of key.matchAll(/\{(\d+)\}/g)) {source+=escape(key.slice(cursor,match.index))+'([\\s\\S]*?)';ids.push(match[1]);cursor=match.index+match[0].length;}
      source+=escape(key.slice(cursor));
      return {key,regex:new RegExp('^'+source+'$'),value,ids,weight:key.replace(/\{\d+\}/g,'').length};
    }).sort((a,b)=>b.weight-a.weight);
    function translate(text,language='en',depth=0) {
      if(language!=='es' || typeof text!=='string' || !text.trim() || depth>8)return text;
      const trimmed=text.trim(),prefix=text.slice(0,text.indexOf(trimmed)),suffix=text.slice(text.indexOf(trimmed)+trimmed.length);
      let result=catalog[trimmed];
      if(result===undefined) {
        for(const pattern of patterns) {
          const match=trimmed.match(pattern.regex);
          if(!match)continue;
          const values={};pattern.ids.forEach((id,index)=>{values[id]=pattern.key==='Account: {0} ({1})' && id==='0' && match[2]==='student' ? match[index+1] : translate(match[index+1],'es',depth+1)});
          result=pattern.value.replace(/\{(\d+)\}/g,(_,id)=>values[id] ?? '');break;
        }
      }
      if(result===undefined) {
        const sentences=trimmed.split(/(?<=[.!?])\s+/);
        const parts=sentences.length>1 ? sentences : trimmed.split(' · ');
        if(parts.length>1)result=parts.map(part=>translate(part,'es',depth+1)).join(sentences.length>1?' ':' · ');
      }
      return prefix+(result ?? trimmed)+suffix;
    }
    return translate;
  }
  if(typeof module!=='undefined' && module.exports) {module.exports={createTranslator};return;}
  const catalogNode=document.getElementById('i18n-catalog');
  const translate=createTranslator(JSON.parse(catalogNode?.textContent || '{}'));
  let language='en';
  try{language=localStorage.getItem('ciclorum-language')==='es'?'es':'en'}catch(error){}
  const sources=new WeakMap(),attributes=new WeakMap();
  const selector=document.getElementById('language-select');
  const skipped=element=>!element || element.closest('script,style,textarea,[translate="no"],[data-i18n-skip]');
  function text(node) {
    if(skipped(node.parentElement))return;
    const cached=sources.get(node);
    const source=cached && cached.last===node.nodeValue ? cached.source : node.nodeValue;
    const last=translate(source,language);
    sources.set(node,{source,last});
    if(node.nodeValue!==last)node.nodeValue=last;
  }
  function attr(element,name) {
    if(skipped(element) || !element.hasAttribute(name))return;
    let cache=attributes.get(element);if(!cache){cache={};attributes.set(element,cache)}
    const current=element.getAttribute(name),previous=cache[name];
    const source=previous && previous.last===current ? previous.source : current;
    const last=translate(source,language);cache[name]={source,last};
    if(current!==last)element.setAttribute(name,last);
  }
  const attrNames=['aria-label','aria-valuetext','alt','title','placeholder','label'];
  function visit(node) {
    if(node.nodeType===3){text(node);return;}
    if(node.nodeType!==1 || skipped(node))return;
    attrNames.forEach(name=>attr(node,name));
    for(const child of node.childNodes)visit(child);
  }
  const options={subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attrNames};
  const observer=new MutationObserver(records=>{
    observer.disconnect();
    for(const record of records) {
      if(record.type==='characterData')text(record.target);
      else if(record.type==='attributes')attr(record.target,record.attributeName);
      else for(const child of record.addedNodes)visit(child);
    }
    observer.observe(document.documentElement,options);
  });
  function setLanguage(value) {
    language=value==='es'?'es':'en';
    observer.disconnect();document.documentElement.lang=language;
    if(selector)selector.value=language;
    visit(document.documentElement);
    observer.observe(document.documentElement,options);
  }
  root.CicloI18n={get language(){return language},get locale(){return language==='es'?'es-PR':'en-US'},translate:source=>translate(source,language)};
  function validationMessage(field) {
    const validity=field.validity;
    if(!validity)return '';
    if(validity.valueMissing)return 'Complete this field.';
    if(validity.typeMismatch && field.type==='email')return 'Enter a valid email address.';
    if(validity.tooShort)return `Use at least ${field.minLength} characters.`;
    if(validity.rangeUnderflow)return `Enter a value of at least ${field.min}.`;
    if(validity.rangeOverflow)return `Enter a value no greater than ${field.max}.`;
    if(validity.stepMismatch || validity.badInput)return 'Enter a whole number.';
    return '';
  }
  document.addEventListener('invalid',event=>{
    if(event.target.setCustomValidity)event.target.setCustomValidity(root.CicloI18n.translate(validationMessage(event.target)));
  },true);
  document.addEventListener('input',event=>{if(event.target.setCustomValidity)event.target.setCustomValidity('');});
  setLanguage(language);
  selector?.addEventListener('change',()=>{
    setLanguage(selector.value);
    try{localStorage.setItem('ciclorum-language',language)}catch(error){}
    document.querySelectorAll('input,select').forEach(field=>{if(field.setCustomValidity)field.setCustomValidity('')});
    document.dispatchEvent(new CustomEvent('ciclorum:languagechange',{detail:{language}}));
  });
})(globalThis);
