'use strict';
/* LexLeb simple voice + chat: no JS frameworks, no paid speech service required. */
const $ = id => document.getElementById(id);
let currentUser=null, conversationId=null;
const SETTINGS_KEY = 'lexleb-cyber-settings-v1';
const state = {turns:[],busy:false,recording:false,recognition:null,recorder:null,recordingStream:null,
 naturalReady:false,playing:null,audioUrl:null,speechToken:0,voices:[],pendingVoiceRequests:new Set(),
 settings:{auto:true,engine:'browser',variant:'',input:'en-US',mic:'browser',research:'off'}};
const citationPattern = /\[(mawad-\d{4}|ahkam-\d{4}|doc-[a-f0-9]{32}-\d+)\]/g;
const escapeHTML = s => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function notice(message){const box=$('toast');box.textContent=message;box.hidden=false;clearTimeout(notice.timer);notice.timer=setTimeout(()=>box.hidden=true,6500)}
function avatar(mode,message){$('avatar-scene').classList.toggle('talking',mode==='talking');$('avatar-scene').classList.toggle('thinking',mode==='thinking');document.querySelector('.counsel-pane').classList.toggle('talking',mode==='talking');$('avatar-status').textContent=message||({ready:'Counsel awaits your testimony',thinking:'Reviewing the case file…',talking:'Addressing the court',listening:'Hearing your testimony…'}[mode]||'Ready');$('stop-audio').hidden=mode!=='talking'}
function scrollConversation(){const list=$('messages');list.scrollTop=list.scrollHeight}
function getPlainSpeech(answer){return String(answer||'').replace(citationPattern,'').replace(/https?:\/\/\S+/g,'').replace(/[#*_`>]+/g,'').replace(/^\s*[-•]\s*/gm,'').replace(/\s+/g,' ').trim()}
function persist(){} // server owns conversation history
function persistSettings(){try{localStorage.setItem(SETTINGS_KEY,JSON.stringify(state.settings))}catch(e){}}
/* ── The Chamber rendering: testimony, counsel, exhibits, assessment. Data handling is unchanged. ── */
const REDUCED=()=>!!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const ARABIC=/[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/;
const EXHIBIT_LETTERS='ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const EXHIBIT_TILTS=[-2.2,1.6,-1,2.4,-1.7,1.1];
const DEFAULT_DISCLAIMER='Historical legal research with synthetic case files; not legal advice.';
const SEAL_PATH=(()=>{let d='';for(let i=0;i<30;i++){const a=i/30*Math.PI*2,r=27.5+(i%2?2.4:-.4)+Math.sin(i*1.9)*1.1;d+=(i?'L':'M')+(32+r*Math.cos(a)).toFixed(1)+' '+(32+r*Math.sin(a)).toFixed(1)}return d+'Z'})();
const SEAL_SVG=`<svg class="seal" viewBox="0 0 64 64" aria-hidden="true"><defs><radialGradient id="wax-grad" cx="38%" cy="32%" r="72%"><stop offset="0" stop-color="#9a3030"/><stop offset=".55" stop-color="#5B1A1A"/><stop offset="1" stop-color="#360d0d"/></radialGradient></defs><path d="${SEAL_PATH}" fill="url(#wax-grad)" stroke="#360d0d" stroke-width="1" stroke-linejoin="round"/><circle cx="32" cy="32" r="18.5" fill="none" stroke="#2a0808" stroke-opacity=".6" stroke-width="2"/><circle cx="31.4" cy="31.4" r="18.5" fill="none" stroke="#d27a72" stroke-opacity=".3"/><g fill="none" stroke="#2a0808" stroke-opacity=".75" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M32 22v19M26 42h12M22 26h20M22 26l-4 8M22 26l4 8M42 26l-4 8M42 26l4 8"/><path d="M17.5 34h9a4.5 2.6 0 0 1-9 0zM37.5 34h9a4.5 2.6 0 0 1-9 0z"/></g></svg>`;
const sourceCache=new Map();
function sourceInfo(id){if(!sourceCache.has(id))sourceCache.set(id,request('/source/'+encodeURIComponent(id)).catch(e=>{sourceCache.delete(id);throw e}));return sourceCache.get(id)}
function sourceTitle(d){if(d.kind==='document')return d.title;return d.kind==='mawad'?`${d.law_name||'Legal article'} · Article ${d.article_number??'?'}`:`${d.court_name||'Court decision'} · ${d.ruling_number??'?'}/${d.ruling_year??'?'}`}
function appendInline(text,parent){for(const part of String(text).split(/(\*\*[^*\n]+\*\*)/g)){if(!part)continue;if(/^\*\*[^*\n]+\*\*$/.test(part)){const s=document.createElement('strong');s.textContent=part.slice(2,-2);parent.append(s)}else parent.append(document.createTextNode(part))}}
function showCitedText(text,parent,letters={}){const chunks=String(text||'').split(/(\[(?:(?:mawad|ahkam)-\d{4}|doc-[a-f0-9]{32}-\d+)\])/g);for(const part of chunks){if(!part)continue;if(/^\[(?:(?:mawad|ahkam)-\d{4}|doc-[a-f0-9]{32}-\d+)\]$/.test(part)){const id=part.slice(1,-1),letter=letters[id],button=document.createElement('button');button.className='ref';button.dataset.source=id;if(letter)button.dataset.exhibit=letter;button.textContent=letter?'Exhibit '+letter:(id.startsWith('mawad')?'Law':id.startsWith('doc-')?'Document':'Ruling');button.title='Open original source '+id;parent.append(button)}else appendInline(part,parent)}}
// Wrap words in spans that fade in one after another. The full text is laid out first, so nothing reflows.
function revealWords(root,{step,max}){
 const items=[];const walker=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT,{acceptNode:n=>n.nodeType===1?(n.classList.contains('ref')?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_SKIP):(n.parentElement?.closest('.ref')||!n.nodeValue.trim()?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT)});
 while(walker.nextNode())items.push(walker.currentNode);
 const units=[];
 for(const node of items){if(node.nodeType===1){node.classList.add('w');units.push(node);continue}
  const frag=document.createDocumentFragment();for(const token of node.nodeValue.split(/(\s+)/)){if(!token)continue;if(/^\s+$/.test(token))frag.append(token);else{const s=document.createElement('span');s.className='w';s.textContent=token;frag.append(s);units.push(s)}}node.replaceWith(frag)}
 const gap=Math.min(step,max/Math.max(units.length,1));units.forEach((u,i)=>u.style.setProperty('--d',Math.round(i*gap)+'ms'));
 return Math.round(units.length*gap)+300}
function exhibitCard(id,letter,i,base){
 const law=id.startsWith('mawad'),b=document.createElement('button');b.type='button';b.className='exhibit';b.dataset.source=id;b.dataset.exhibit=letter;
 b.style.setProperty('--r',EXHIBIT_TILTS[i%EXHIBIT_TILTS.length]+'deg');b.style.setProperty('--d',Math.round(base+i*170)+'ms');
 b.innerHTML=`<span class="stamp">Exhibit ${escapeHTML(letter)}</span><span class="ex-kind">${law?'Legal article':id.startsWith('doc-')?'Uploaded document':'Court ruling'}</span><span class="ex-title">${escapeHTML(id)}</span><span class="ex-snip" dir="auto"></span><span class="ex-open">Open the file →</span>`;
 b.setAttribute('aria-label',`Exhibit ${letter}: open ${law?'legal article':'court ruling'} ${id}`);
 sourceInfo(id).then(d=>{const title=sourceTitle(d);b.querySelector('.ex-title').textContent=title;const snip=String(d.current_excerpt||d.snippet||d.text||'').replace(/\s+/g,' ').trim().slice(0,240);const s=b.querySelector('.ex-snip');s.textContent=snip;s.classList.toggle('ar',ARABIC.test(snip));b.setAttribute('aria-label',`Exhibit ${letter}: ${title}`)}).catch(()=>{});
 return b}
function externalExhibit(src,letter,i,base){
 let host='';try{host=new URL(src.url).hostname}catch(e){}
 const a=document.createElement('a');a.className='exhibit external';a.href=src.url;a.target='_blank';a.rel='noopener noreferrer';
 a.style.setProperty('--r',EXHIBIT_TILTS[i%EXHIBIT_TILTS.length]+'deg');a.style.setProperty('--d',Math.round(base+i*170)+'ms');
 a.innerHTML=`<span class="stamp">Exhibit ${escapeHTML(letter)}</span><span class="ex-kind">Online research</span><span class="ex-title" dir="auto">${escapeHTML(src.title||host)}</span><span class="ex-snip">${escapeHTML(host)}</span><span class="ex-open">Open website ↗</span>`;
 return a}
function assessmentCard(text,delay,animate){
 const a=document.createElement('aside');a.className='assessment'+(animate?' animate':'');a.style.setProperty('--d',Math.round(delay)+'ms');a.setAttribute('aria-label',"Counsel's assessment");
 a.innerHTML=`${SEAL_SVG}<div><h4>Counsel's Assessment</h4><p class="assess-text"></p><p class="assess-note">Research only · Not legal advice.</p></div>`;
 a.querySelector('.assess-text').textContent=text;return a}
function messageElement(turn,animate=false){const box=document.createElement('article');box.className='msg '+turn.role+(turn.error?' error':'')+(animate?' anim':'');const label=document.createElement('div');label.className='msg-label';label.textContent=turn.role==='user'?'Testimony':'Counsel';box.append(label);
 if(turn.role==='user'){const el=document.createElement('div');el.className='user-text';el.dir='auto';if(ARABIC.test(turn.content))el.classList.add('ar');el.textContent=turn.content;box.append(el);
  if(animate){const ms=revealWords(el,{step:24,max:850});el.classList.add('typing');setTimeout(()=>el.classList.remove('typing'),ms+200)}return box}
 // Letter exhibits in the order the reply first cites them, so the text reads A, B, C…
 const valid=new Set(turn.source_ids||[]),cited=[...String(turn.content).matchAll(/\[((?:(?:mawad|ahkam)-\d{4}|doc-[a-f0-9]{32}-\d+))\]/g)].map(m=>m[1]).filter(id=>valid.has(id));
 const ids=[...new Set([...cited,...valid])],letters={};ids.forEach((id,i)=>letters[id]=EXHIBIT_LETTERS[i]||String(i+1));
 const card=document.createElement('div');card.className='counsel-card';
 const reply=document.createElement('div');reply.className='reply';const paragraphs=turn.content.trim().split(/\n\s*\n/).filter(Boolean);for(const p of paragraphs){const el=document.createElement('p');el.dir='auto';showCitedText(p,el,letters);reply.append(el)}card.append(reply);
 const controls=document.createElement('div');controls.className='message-actions';
 const listen=document.createElement('button');listen.className='text-action';listen.textContent='♫ Listen to full answer';
 listen.title='Speak the complete response';listen.addEventListener('click',()=>speak(getPlainSpeech(turn.content)));
 controls.append(listen);
 if(turn.spoken && turn.spoken.length+50<getPlainSpeech(turn.content).length){
  const quick=document.createElement('button');quick.className='text-action';quick.textContent='Quick take';
  quick.title='Speak just the first useful takeaway';quick.addEventListener('click',()=>speak(turn.spoken));controls.append(quick)
 }
 if(turn.usage){const cost=document.createElement('span');cost.className='tiny-cost';cost.textContent=`${turn.usage.input_tokens||0} input · ${turn.usage.output_tokens||0} output · ${turn.usage.thought_tokens||0} thinking tokens${turn.usage.model_requests ? ` · ${turn.usage.model_requests} API calls` : ''}`;controls.append(cost)}
 if(turn.trace?.length){const details=document.createElement('details');details.className='agent-trace';const summary=document.createElement('summary');summary.textContent=`Research activity · ${turn.trace.length} tool calls`;details.append(summary);for(const t of turn.trace){const line=document.createElement('pre');line.textContent=`Round ${t.round} · ${t.tool} · ${t.status} · ${t.duration_ms} ms\n${JSON.stringify(t.arguments)}\n${(t.source_ids||[]).join(', ')}`;details.append(line)}card.append(details)}
 card.append(controls);box.append(card);
 let finished=animate?revealWords(reply,{step:32,max:2400}):0;
 const external=(turn.external_sources||[]).filter(s=>s.url&&s.url.startsWith('https://'));
 if(ids.length||external.length){const desk=document.createElement('div');desk.className='desk'+(animate?' animate':'');
  const cap=document.createElement('div');cap.className='desk-label';cap.textContent=`Exhibits on the desk · ${ids.length+external.length}`;desk.append(cap);
  const base=animate?Math.min(finished*.55,1400):0;
  ids.forEach((id,i)=>desk.append(exhibitCard(id,letters[id],i,base)));
  external.forEach((src,j)=>desk.append(externalExhibit(src,EXHIBIT_LETTERS[ids.length+j]||String(ids.length+j+1),ids.length+j,base)));
  box.append(desk);if(animate)finished=Math.max(finished,base+(ids.length+external.length)*170+450)}
 if(!turn.error)box.append(assessmentCard(turn.disclaimer||DEFAULT_DISCLAIMER,animate?finished:0,animate));
 return box}
function draw(){const list=$('messages');list.innerHTML='';for(const turn of state.turns)list.append(messageElement(turn));$('intro').hidden=state.turns.length>0;scrollConversation()}
// Add one new turn with its entrance animation (history redraws stay instant).
function appendTurn(turn){const list=$('messages');$('intro').hidden=true;const el=messageElement(turn,!REDUCED());list.append(el);if(turn.role==='assistant')list.scrollTop=Math.max(0,el.offsetTop-14);else scrollConversation();return el}
let settleTimer=null;
function busy(value){state.busy=value;$('send').disabled=value;$('message-input').disabled=value;const t=$('typing');clearTimeout(settleTimer);
 if(value){t.classList.remove('settled');$('typing-text').textContent='Counsel is reviewing the case file…';t.hidden=false;scrollConversation()}
 else if(!t.hidden){t.classList.add('settled');$('typing-text').textContent='Counsel has reached a view.';settleTimer=setTimeout(()=>{t.hidden=true;t.classList.remove('settled')},REDUCED()?0:900)}
 avatar(value?'thinking':'ready')}
async function request(path,options={}){const res=await fetch('/api'+path,options);let payload=null;try{payload=await res.json()}catch(e){}if(!res.ok)throw new Error(typeof payload?.detail==='string'?payload.detail:`Request failed (${res.status})`);return payload}
async function sendMessage(text=null){if(state.busy)return;if(!currentUser||!conversationId){$('auth-dialog').showModal();return;}const input=$('message-input');const message=(text??input.value).trim();if(!message)return;if(message.length>5000){notice('Message too long. Please shorten it.');return;}stopSpeech();window.Chamber?.strike();
 // Conversation history is loaded on the server.
 const testimony={role:'user',content:message};state.turns.push(testimony);input.value='';appendTurn(testimony);persist();busy(true);
 try{const result=await request('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message,conversation_id:conversationId,research:state.settings.research||'off'})});const reply={role:'assistant',content:result.answer||'Sorry, no answer was returned.',spoken:result.spoken_answer||getPlainSpeech(result.answer),source_ids:result.source_ids||[],external_sources:result.external_sources||[],usage:result.usage,trace:result.trace,model:result.model,disclaimer:result.disclaimer};state.turns.push(reply);busy(false);appendTurn(reply);persist();if(state.settings.auto && result.provider==='gemini')await speak(getPlainSpeech(reply.content))}
 catch(error){const failed={role:'assistant',error:true,content:'I could not connect to Gemini just now. Your case is still here; please try again.\n\n'+String(error.message||'')};state.turns.push(failed);busy(false);appendTurn(failed);persist();notice('Unable to complete that reply. Check the backend terminal.')}}
function stopSpeech(){state.speechToken++;for(const c of state.pendingVoiceRequests){c.abort()}state.pendingVoiceRequests.clear();window.speechSynthesis?.cancel();if(state.playing){state.playing.pause();state.playing.src='';state.playing=null}if(state.audioUrl){URL.revokeObjectURL(state.audioUrl);state.audioUrl=null}avatar('ready')}
function rankVoice(v){const n=v.name.toLowerCase();return (n.includes('natural')?150:0)+(n.includes('online')?70:0)+(n.includes('microsoft')?40:0)+(n.includes('google')?25:0)+(n.includes('aria')?30:0)+(n.includes('jenny')?25:0)+(n.includes('guy')?20:0)+(n.includes('david')?8:0)}
function updateVoices(){const all=window.speechSynthesis?.getVoices()||[];state.voices=all.filter(v=>v.lang.toLowerCase().startsWith('en')).sort((a,b)=>rankVoice(b)-rankVoice(a));refreshVoiceOptions()}
function refreshVoiceOptions(){const select=$('voice-variant'),natural=state.settings.engine==='natural';select.innerHTML='';if(natural){const options=[['am_michael','Michael · male'],['am_adam','Adam · male'],['af_heart','Heart · female'],['af_sarah','Sarah · female']];options.forEach(([value,label])=>select.add(new Option(label,value)));if(!options.some(x=>x[0]===state.settings.variant))state.settings.variant='am_michael'}else{if(!state.voices.length)select.add(new Option('System default English',''));else for(const voice of state.voices)select.add(new Option(voice.name+' · '+voice.lang,voice.name));if(!state.voices.some(x=>x.name===state.settings.variant))state.settings.variant=state.voices[0]?.name||''}select.value=state.settings.variant;persistSettings()}
// Kokoro runs locally, and generation time depends on the computer. Never leave
// the avatar permanently stuck in “Preparing”: ask for a tiny first clip and
// fall back to an immediate browser voice when the first clip times out.
function voiceChunks(text){
 const words=String(text||'').trim().split(/\s+/).filter(Boolean);
 const out=[];let current='';
 // A quick first phrase means the lawyer starts speaking much earlier.
 for(const word of words){
   const limit=out.length===0?55:95;
   if(current && (current+' '+word).length>limit){out.push(current);current=''}
   current+=(current?' ':'')+word;
   if(/[.!?]$/.test(word)&&current.length>=32){out.push(current);current=''}
 }
 if(current)out.push(current);
 return out.filter(Boolean);
}
async function speak(text){
 if(!text)return;
 stopSpeech();
 const token=++state.speechToken,clean=getPlainSpeech(text);
 if(state.settings.engine!=='natural')return browserSpeak(clean,token);
 if(!state.naturalReady){notice('Natural voice is not available. Using an English browser voice.');return browserSpeak(clean,token)}
 const chunks=voiceChunks(clean);
 if(!chunks.length)return;
 avatar('thinking','Preparing your voice…');
 let playedAnything=false;
 let nextUnspokenIndex=0;
 const inFlight=new Map();
 function getClip(i){
   if(!inFlight.has(i)){
     const controller=new AbortController();
     state.pendingVoiceRequests.add(controller);
     const promise=(async()=>{
       const timeout=setTimeout(()=>controller.abort(),i===0?12000:25000);
       try{
         const response=await fetch('/api/voice/speak',{
           method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,
           body:JSON.stringify({text:chunks[i],voice:state.settings.variant||'am_michael'})
         });
         if(!response.ok){const error=await response.json().catch(()=>({}));throw Error(error.detail||`Natural voice server returned ${response.status}`)}
         return await response.blob();
       }finally{clearTimeout(timeout);state.pendingVoiceRequests.delete(controller)}
     })();
     inFlight.set(i,promise);
   }
   return inFlight.get(i);
 }
 try{
   for(let i=0;i<chunks.length;i++){
     nextUnspokenIndex=i;
     const blob=await getClip(i);
     if(token!==state.speechToken)return;
     // Generating while the prior clip plays can reduce pauses without
     // needing a second model instance or another paid service.
     if(i+1<chunks.length)getClip(i+1).catch(()=>{});
     const url=URL.createObjectURL(blob);state.audioUrl=url;
     const audio=new Audio(url);state.playing=audio;
     await new Promise((resolve,reject)=>{
       audio.onended=resolve;
       audio.onerror=()=>reject(new Error('Browser could not decode the audio'));
       audio.play().then(()=>{
         playedAnything=true;
         if(token===state.speechToken)avatar('talking','Speaking to you…');
       }).catch(reject);
     });
     nextUnspokenIndex=i+1;
     if(state.playing===audio)state.playing=null;
     URL.revokeObjectURL(url);if(state.audioUrl===url)state.audioUrl=null;
     if(token!==state.speechToken)return;
   }
   if(token===state.speechToken)stopSpeech();
 }catch(error){
   if(token!==state.speechToken)return;
   // The tiny direct WAV test can succeed while a longer TTS generation takes
   // minutes on a CPU. Don't hold the entire chat hostage to that latency.
   for(const controller of state.pendingVoiceRequests)controller.abort();
   state.pendingVoiceRequests.clear();
   if(state.playing){state.playing.pause();state.playing=null}
   if(state.audioUrl){URL.revokeObjectURL(state.audioUrl);state.audioUrl=null}
   const slow=error?.name==='AbortError';
   notice(slow?'Natural voice was slow. Using the faster browser voice for this reply.':'Natural voice issue: '+error.message+'. Using browser voice.');
   // Keep reading the REST of the answer even if Kokoro fails partway.
   // Do not restart from the beginning and do not silently stop at a summary.
   const remaining=chunks.slice(nextUnspokenIndex).join(' ');
   if(remaining){
     avatar('ready','Switching to fast speech…');
     browserSpeak(remaining,token);
   }else if(token===state.speechToken)stopSpeech();
 }
}
function browserSpeak(text,token){
 if(!('speechSynthesis' in window)){
  notice('Your browser does not support speech output.');avatar('ready');return;
 }
 const segments=voiceChunks(text);
 let ix=0;
 function next(){
  if(token!==state.speechToken)return;
  if(ix>=segments.length){stopSpeech();return}
  const utterance=new SpeechSynthesisUtterance(segments[ix++]);
  utterance.lang='en-US';
  const voice=state.voices.find(v=>v.name===state.settings.variant)||state.voices[0];
  if(voice)utterance.voice=voice;
  utterance.rate=.99;utterance.pitch=1.02;utterance.volume=1;
  utterance.onstart=()=>{if(token===state.speechToken)avatar('talking')};
  utterance.onend=next;
  utterance.onerror=event=>{
   if(token!==state.speechToken)return;
   if(event.error!=='interrupted'&&event.error!=='canceled')notice('Browser speech issue: '+event.error);
   stopSpeech();
  };
  speechSynthesis.speak(utterance);
 }
 next();
}
let sourceReturnFocus=null;
async function openSource(id,letter){try{const d=await sourceInfo(id);$('source-title').textContent=sourceTitle(d);$('source-kind').textContent=(d.kind==='mawad'?'Legal article':d.kind==='document'?'Uploaded document':'Court ruling')+' · '+id;const meta=d.kind==='document'?'User-supplied training document':d.kind==='mawad'?'Original legal article · effective date listed: '+(d.start_date||'unknown'):'Court summary · '+(d.ruling_date||'date unknown');$('source-meta').textContent=meta;const text=d.current_excerpt||d.text||d.snippet||'No text available';const pre=$('source-text');pre.textContent=text;pre.classList.toggle('ar',ARABIC.test(text));pre.scrollTop=0;$('source-stamp').textContent=letter?'Exhibit '+letter:'On the record';$('source-url').hidden=!d.article_url;if(d.article_url)$('source-url').href=d.article_url;sourceReturnFocus=document.activeElement;$('source-modal').hidden=false;document.body.style.overflow='hidden';$('close-source').focus()}catch(e){notice('Cannot load source: '+e.message)}}
function closeSource(){if($('source-modal').hidden)return;$('source-modal').hidden=true;document.body.style.overflow='';sourceReturnFocus?.focus?.();sourceReturnFocus=null}
async function reset(){if(state.busy)return;if(!currentUser){$('auth-dialog').showModal();return}try{const c=await request('/conversations',{method:'POST'});await loadConversation(c.id);notice('New conversation started');if($('workspace').open)await refreshWorkspace()}catch(e){notice(e.message)}}
// A click starts listening. A second click is the ONLY action that sends the dictation.
function setMicActive(on){
 state.recording=on;
 $('mic-button').classList.toggle('recording',on);
 $('mic-button').setAttribute('aria-label',on?'Stop recording and send':'Speak your message');
 $('mic-button').title=on?'Stop recording and send':'Speak your message';
 $('mic-hint').textContent=on?'Recording — click microphone again to send':'Type or speak · English or Arabic';
 if(!state.busy)avatar(on?'listening':'ready');
}
async function mic(){
 if(state.busy)return;
 if(state.recording){
  if(state.recorder)state.recorder.stop(); // Local Whisper already supports click-to-stop.
  else if(state.recognition?.finishLexLeb)state.recognition.finishLexLeb();
  else if(state.recognition)state.recognition.stop();
  setMicActive(false);
  return;
 }
 if(state.settings.mic==='local')return localMicrophone();
 return browserMicrophone();
}
function browserMicrophone(){
 const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR){notice('Browser speech recognition unavailable. Try Chrome or Edge, or enable local Whisper.');return}
 stopSpeech(); // Prevent the lawyer's own voice from being picked up.
 const r=new SR();
 state.recognition=r;
 r.lang=state.settings.input;
 r.interimResults=true;
 r.continuous=true;
 let previousText=$('message-input').value.trim();
 let currentText='';
 let userStopped=false;
 let finished=false;
 let restartTimer=null;
 let stopTimer=null;
 function finish(send=true){
  if(finished)return;
  finished=true;
  clearTimeout(restartTimer);
  clearTimeout(stopTimer);
  if(state.recognition===r)state.recognition=null;
  setMicActive(false);
  const message=$('message-input').value.trim();
  if(send && message)sendMessage(message);
  else if(send)notice('Nothing was recognized. Try speaking closer to the microphone.');
 }
 // Called only when the user clicks the microphone a second time.
 r.finishLexLeb=()=>{
  if(finished)return;
  userStopped=true;
  clearTimeout(restartTimer);
  setMicActive(false);
  try{r.stop()}catch(e){finish();return}
  // Some browsers never fire onend if recording ended between recognition sessions.
  stopTimer=setTimeout(()=>finish(),900);
 };
 r.onresult=e=>{
  if(finished)return;
  let finalText='';
  let interimText='';
  for(const result of e.results){
   const text=result[0]?.transcript||'';
   if(result.isFinal)finalText+=text+' ';
   else interimText+=text+' ';
  }
  currentText=(finalText+' '+interimText).replace(/\s+/g,' ').trim();
  $('message-input').value=[previousText,currentText].filter(Boolean).join(' ').trim();
 };
 r.onerror=e=>{
  if(finished||userStopped)return;
  if(e.error==='no-speech'||e.error==='aborted')return;
  notice('Microphone: '+e.error+'. You can still send the text manually.');
  userStopped=true;
  try{r.abort()}catch(err){}
  finish(false);
 };
 r.onend=()=>{
  if(finished||state.recognition!==r)return;
  if(userStopped||!state.recording){finish();return}
  // Chrome may end a recognition session on silence even with continuous=true.
  // Preserve everything said so far and resume; NEVER send due to silence.
  previousText=[previousText,currentText].filter(Boolean).join(' ').replace(/\s+/g,' ').trim();
  currentText='';
  restartTimer=setTimeout(()=>{
   if(finished||userStopped||!state.recording)return;
   try{r.start()}
   catch(e){notice('Microphone could not restart: '+e.message);finish(false)}
  },220);
 };
 try{r.start();setMicActive(true)}
 catch(e){finish(false);notice('Could not start microphone: '+e.message)}
}
async function localMicrophone(){try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});state.recordingStream=stream;const type=['audio/webm;codecs=opus','audio/webm','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t))||'';const recorder=new MediaRecorder(stream,type?{mimeType:type}:{});state.recorder=recorder;const chunks=[];recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};recorder.onstop=async()=>{stream.getTracks().forEach(t=>t.stop());state.recorder=null;state.recordingStream=null;setMicActive(false);const blob=new Blob(chunks,{type:recorder.mimeType});const form=new FormData();form.append('file',blob,recorder.mimeType.includes('mp4')?'audio.m4a':'audio.webm');avatar('thinking','Transcribing your question…');try{const result=await request('/transcribe',{method:'POST',body:form});if(result.text){$('message-input').value=result.text;await sendMessage(result.text)}else notice('No voice recognized.')}catch(e){notice('Local transcription: '+e.message)}finally{avatar('ready')}};recorder.start();setMicActive(true)}catch(e){notice('Microphone permission failed: '+e.message)}}
async function init(){try{const settings=JSON.parse(localStorage.getItem(SETTINGS_KEY)||'{}');state.settings={...state.settings,...settings}}catch(e){}draw();$('auto-voice').checked=state.settings.auto;$('voice-engine').value=state.settings.engine;$('input-lang').value=state.settings.input;$('mic-engine').value=state.settings.mic;$('web-research').value=state.settings.research||'off';
 updateVoices();if('speechSynthesis' in window){speechSynthesis.addEventListener?.('voiceschanged',updateVoices)}
 try{const health=await request('/health');$('web-research').disabled=!health.online_research;if(!health.online_research){state.settings.research='off';$('web-research').value='off'}$('connection').classList.add('ready');$('connection').innerHTML='<i></i> '+(health.gemini_configured?'Gemini configured':'Evidence mode');$('law-count').textContent=health.records.mawad.toLocaleString();$('ruling-count').textContent=health.records.ahkam.toLocaleString()}catch(e){$('connection').classList.add('offline');$('connection').innerHTML='<i></i> Backend offline'}
 try{const voice=await request('/voice/status');state.naturalReady=voice.available;if(state.naturalReady&&state.settings.engine==='browser'&&!localStorage.getItem(SETTINGS_KEY)){state.settings.engine='natural';$('voice-engine').value='natural'}refreshVoiceOptions();$('voice-note').textContent=voice.available?'Natural voice enabled. If your CPU is slow, LexLeb switches to the faster browser voice instead of waiting indefinitely.':'Natural voice is an optional free local model; see README.md for setup.';if(voice.available)fetch('/api/voice/warm').catch(()=>{})}catch(e){refreshVoiceOptions()}}
$('send').addEventListener('click',()=>sendMessage());$('message-input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMessage()}});$('new-chat').addEventListener('click',reset);$('mic-button').addEventListener('click',mic);$('stop-audio').addEventListener('click',stopSpeech);
$('auto-voice').addEventListener('change',e=>{state.settings.auto=e.target.checked;persistSettings();if(!state.settings.auto)stopSpeech()});$('voice-engine').addEventListener('change',e=>{stopSpeech();state.settings.engine=e.target.value;state.settings.variant='';refreshVoiceOptions();if(state.settings.engine==='natural'&&!state.naturalReady)notice('Install the free natural voice model first; instructions are in README.md.')});$('voice-variant').addEventListener('change',e=>{state.settings.variant=e.target.value;persistSettings()});$('input-lang').addEventListener('change',e=>{state.settings.input=e.target.value;persistSettings()});$('mic-engine').addEventListener('change',e=>{state.settings.mic=e.target.value;persistSettings()});$('web-research').addEventListener('change',e=>{state.settings.research=e.target.value;persistSettings();if(e.target.value!=='off')notice('Online grounding may incur Google fees. One research tool request per reply.')});
document.querySelectorAll('[data-prompt]').forEach(b=>b.addEventListener('click',()=>sendMessage(b.dataset.prompt)));document.addEventListener('click',e=>{const cite=e.target.closest?.('[data-source]');if(cite)openSource(cite.dataset.source,cite.dataset.exhibit);if(e.target.dataset.close==='true')closeSource()});$('close-source').addEventListener('click',closeSource);document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeSource();if(state.recording)mic();else stopSpeech()}});window.addEventListener('beforeunload',stopSpeech);

async function loadConversation(id){stopSpeech();const data=await request('/conversations/'+encodeURIComponent(id));conversationId=id;state.turns=data.turns;sourceCache.clear();draw()}
async function establishAccount(){currentUser=await request('/auth/me');const chats=await request('/conversations');if(chats.length)await loadConversation(chats[0].id);else await reset();if($('auth-dialog').open)$('auth-dialog').close()}
async function authenticate(register=false){const email=$('auth-email').value,password=$('auth-password').value;if(!$('auth-form').reportValidity())return;const body=JSON.stringify({email,password});const options={method:'POST',headers:{'Content-Type':'application/json'},body};try{if(register)await request('/auth/register',options);await request('/auth/login',options);$('auth-password').value='';$('auth-error').textContent='';await establishAccount()}catch(e){$('auth-error').textContent=e.message}}
$('auth-form').addEventListener('submit',e=>{e.preventDefault();authenticate()});$('register-account').onclick=()=>authenticate(true);$('auth-dialog').addEventListener('cancel',e=>e.preventDefault());
function rowAction(parent,label,callback){const b=document.createElement('button');b.className='button-brass';b.textContent=label;b.onclick=async()=>{try{await callback()}catch(e){$('workspace-status').textContent=e.message}};parent.append(b)}
async function refreshWorkspace(){if(!currentUser)return;const w=$('workspace');$('account-label').textContent=currentUser.email+' · '+currentUser.role;$('shared-label').hidden=currentUser.role!=='admin';$('document-shared').checked=false;$('document-preview').hidden=true;const chats=await request('/conversations');const list=$('conversation-list');list.replaceChildren();for(const c of chats){const row=document.createElement('div');row.className='lab-row';const label=document.createElement('span');label.textContent=c.title+(c.id===conversationId?' · current':'');row.append(label);rowAction(row,'Open',async()=>{if(state.busy)return;await loadConversation(c.id);w.close()});rowAction(row,'Delete',async()=>{if(state.busy||!confirm('Delete this conversation?'))return;await request('/conversations/'+c.id,{method:'DELETE'});if(c.id===conversationId)await reset();await refreshWorkspace()});list.append(row)}const docs=await request('/documents');const dl=$('document-list');dl.replaceChildren();for(const d of docs){const row=document.createElement('div');row.className='lab-row';const name=document.createElement('span');name.textContent=d.title+' · '+d.chunks+' chunks'+(d.shared?' · shared':' · private');row.append(name);rowAction(row,'Read',async()=>{const data=await request('/documents/'+d.id);$('document-preview').textContent=data.chunks.map(x=>x.id+'\n'+x.text).join('\n\n');$('document-preview').hidden=false});if(d.owner===currentUser.id)rowAction(row,'Delete',async()=>{if(confirm('Delete document and index entries?')){await request('/documents/'+d.id,{method:'DELETE'});sourceCache.clear();await refreshWorkspace()}});dl.append(row)}}
$('workspace-open').onclick=async()=>{if(state.busy)return;if(!currentUser){$('auth-dialog').showModal();return}try{await refreshWorkspace();$('workspace').showModal()}catch(e){notice(e.message)}};$('workspace-close').onclick=()=>$('workspace').close();$('workspace-new').onclick=reset;
$('upload-form').onsubmit=async e=>{e.preventDefault();const form=new FormData();form.append('file',$('document-file').files[0]);form.append('shared',String($('document-shared').checked));try{await request('/documents',{method:'POST',body:form});$('upload-form').reset();await refreshWorkspace();$('workspace-status').textContent='Document indexed.'}catch(e){$('workspace-status').textContent=e.message}};
$('logout').onclick=async()=>{if(state.busy||state.recording)return;try{await request('/auth/logout',{method:'POST'});stopSpeech();currentUser=null;conversationId=null;state.turns=[];sourceCache.clear();$('message-input').value='';draw();$('workspace').close();$('auth-dialog').showModal()}catch(e){notice(e.message)}};
init();establishAccount().catch(()=>{$('auth-dialog').showModal()});
