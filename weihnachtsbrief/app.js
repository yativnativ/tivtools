(function(){
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const KEY='tiv-weihnachtsbrief.v1', NL_DONE='tiv_tools_nl_done';
const BOOK_URL='https://this-is-vegan.com/vegane-weihnachten-rezeptbuch/';
const MENU='Maronensuppe, Pilz-Wellington mit Rotkohl und Kartoffelklößen und zum Nachtisch Bratapfel mit Vanillesoße';

/* ---------- Tiere ---------- */
const TIERE={
 gans:{tier:'Gans',g:'f',nom:'die Gans',akk:'die Gans',ort:'im Ofen',hitze:'Bei 180 Grad.',neben:'neben Rotkohl und Klößen',hin:[
  'Und dann immer diese treue Begleitung: Rotkohl auf der einen Seite, Klöße auf der anderen. Wir drei waren ein eingespieltes Team.',
  'Ich gebe zu, ich hatte schon immer eine Schwäche für Äpfel und Majoran. [Du|Sie|Ihr] übrigens auch, soweit ich mich erinnere.']},
 ente:{tier:'Ente',g:'f',nom:'die Ente',akk:'die Ente',ort:'im Bräter',hitze:'Bei 200 Grad.',neben:'in Orangensoße',hin:[
  'Mit Orangensoße [fandest du|fanden Sie|fandet ihr] mich immer am schönsten. Das hat mir damals sehr geschmeichelt.',
  'Ich weiß noch, wie [du|Sie|ihr] immer gesagt [hast|haben|habt], das Beste an mir sei meine knusprige Seite.']},
 karpfen:{tier:'Karpfen',g:'m',nom:'der Karpfen',akk:'den Karpfen',ort:'im Kochtopf',hitze:'Ganz in Blau.',neben:'neben Salzkartoffeln und Meerrettich',hin:[
  '[Weißt du|Wissen Sie|Wisst ihr] noch, wie ich vor dem Fest sogar ein paar Tage in [deiner|Ihrer|eurer] Badewanne wohnen durfte? Die Kinder haben mir einen Namen gegeben.',
  'Ich war immer eher der stille Typ. Aber an Heiligabend, ganz in Blau, da war ich jedes Jahr der Star des Abends.']},
 wuerstchen:{tier:'Würstchen',g:'n',nom:'das Würstchen',akk:'das Würstchen',ort:'im heißen Wasser',hitze:'Bei 90 Grad.',neben:'neben dem Kartoffelsalat',hin:[
  'Kartoffelsalat und ich – seit Jahrzehnten unzertrennlich, jeden Heiligabend aufs Neue. Manche nennen uns das Traumpaar der deutschen Weihnacht.',
  'Ich war nie das Aufwendigste auf dem Tisch, das weiß ich. Aber auf mich war Verlass: kurz ins heiße Wasser, und schon war ich da.']},
 truthahn:{tier:'Truthahn',g:'m',nom:'der Truthahn',akk:'den Truthahn',ort:'im Ofen',hitze:'Stundenlang.',neben:'mit Füllung im Bauch',hin:[
  'Ich war immer der Mittelpunkt der Tafel. Alle haben mich bewundert, es wurden sogar Fotos gemacht. Nur meine Füllung war mir immer ein bisschen unangenehm.',
  'Ich weiß noch, wie lange [du|Sie|ihr] immer in der Küche auf mich gewartet [hast|haben|habt]. Stunden! So viel Geduld hatte noch nie jemand mit mir.']},
 reh:{tier:'Reh',g:'n',nom:'das Reh',akk:'das Reh',ort:'im Schmortopf',hitze:'Mit Rotwein.',neben:'neben Spätzle und Preiselbeeren',hin:[
  'Kennengelernt haben wir uns ja im Wald, ganz zufällig. Später sahen wir uns dann eher in der Küche wieder. Mit Preiselbeeren.',
  'Ich war nie gern im Mittelpunkt, eher scheu. Aber an Weihnachten [hast du|haben Sie|habt ihr] mich trotzdem jedes Jahr mit an den Tisch genommen.']}
};
const FR_ORDER=['ente','karpfen','wuerstchen','gans','truthahn','reh'];
const ART={f:'die',m:'der',n:'das'}, DIES={f:'dieselbe',m:'derselbe',n:'dasselbe'};
const POSS={f:['Deine','Ihre','Eure'],m:['Dein','Ihr','Euer'],n:['Dein','Ihr','Euer']};

/* ---------- Textbausteine ----------
 [du|Sie|ihr] wählt die Ansprache, {x} setzt Werte ein, «…» entfällt ohne Menü, h: nur bei diesem Humor, w: nur tier oder ich.
 Grundsatz: Der Absender ist ein Bekannter vom Festtagstisch, kein verloren geglaubter Freund. Keine Schuldzuweisung, das PS löst auf. */
const B={
 anrede:{jung:['Hey {n},','Hallo {n},','Hi {n},'],mittel:['{Lieb} {n},','Hallo {n},'],alt:['{Lieb} {n},','{Teuer} {n},']},
 einstieg:{
  jung:['wir sehen uns ja immer nur einmal im Jahr, an Weihnachten. Und jedes Mal ist es so schnell vorbei. Deshalb schreib ich [dir|Ihnen|euch] dieses Jahr schon vorher, ganz in Ruhe.',
   'ich weiß, das hier kommt ein bisschen aus dem Nichts. {echt} Wer macht so was noch? Aber wir kennen uns schon so lange, da wurde es echt mal Zeit.'],
  mittel:['wir kennen uns nun schon so viele Jahre, und doch sehen wir uns immer nur zu einem einzigen Anlass: an Weihnachten. Dieses Jahr möchte ich [dir|Ihnen|euch] vorher ein paar Zeilen schreiben.',
   'vielleicht [wunderst du dich|wundern Sie sich|wundert ihr euch] über Post von mir. Wir sehen uns ja sonst nur an den Feiertagen. Aber dieses Jahr gibt es etwas, das ich [dir|Ihnen|euch] vorher sagen möchte.'],
  alt:['ich hoffe, {dieser} [dich|Sie|euch] bei bester Gesundheit. Seit vielen Jahren sehen wir uns zum Fest, und jedes Mal ist die Zeit viel zu kurz. Darum schreibe ich [dir|Ihnen|euch] in diesem Jahr vorab ein paar Zeilen.',
   'in einer Zeit, in der alle nur noch kurze Nachrichten auf dem Handy schreiben, möchte ich mir die Zeit für ein paar ordentliche Zeilen nehmen. Wir kennen uns schließlich schon so viele Weihnachten lang – das gehört sich einfach so.'],
  ich:{
   jung:['ich schreib [dir|Ihnen|euch] heute mal ganz in Ruhe, weil mir vor Weihnachten etwas am Herzen liegt.'],
   mittel:['bevor der Trubel der Feiertage losgeht, möchte ich [dir|Ihnen|euch] in Ruhe ein paar Zeilen schreiben. Mir liegt nämlich etwas am Herzen.'],
   alt:['bevor die Feiertage beginnen, möchte ich [dir|Ihnen|euch] in Ruhe ein paar Zeilen schreiben, denn mir liegt etwas am Herzen.']}},
 erinnerung:{
  jung:['[Weißt du|Wissen Sie|Wisst ihr] noch, wie es immer war? Das ganze Haus hat geduftet, alle saßen zusammen, und ich war mittendrin. [Du hast|Sie haben|Ihr habt] mal gesagt, ohne mich wäre es gar kein richtiges Weihnachten. Das hat mich echt berührt.',
   'Ehrlich, ich war bei so vielen Festen dabei. Jedes Jahr am selben Tisch, jedes Jahr mit derselben Vorfreude in [deinen|Ihren|euren] Augen. Ich glaube, niemand hat sich so sehr auf mich gefreut wie [du|Sie|ihr].'],
  mittel:['[Weißt du|Wissen Sie|Wisst ihr] noch, wie es immer war? Das ganze Haus duftete, die Familie saß beisammen, und mittendrin – ich. Ohne mich, so [hast du|haben Sie|habt ihr] einmal gesagt, wäre es gar kein richtiges Weihnachten.',
   'Wir haben so viele Feste miteinander verbracht. Ich war immer pünktlich zur Stelle, und [du hast|Sie haben|ihr habt] mich jedes Mal mit so viel Vorfreude erwartet. Ich glaube, niemand hat sich je so auf mich gefreut wie [du|Sie|ihr].'],
  alt:['Ich erinnere mich noch gut an all die Weihnachtsfeste, die wir gemeinsam erlebt haben. Der festlich gedeckte Tisch, das gute Geschirr, die ganze Familie beisammen – und ich stets in der Mitte. [Du hast|Sie haben|Ihr habt] einmal gesagt, ohne mich sei es kein richtiges Fest. Das habe ich nie vergessen.',
   'Über all die Jahre war auf mich stets Verlass. Ob es draußen schneite oder nicht, ob die Kinder noch klein oder längst erwachsen waren: Ich war immer dabei. Und [du hast|Sie haben|ihr habt] mich jedes Jahr aufs Neue mit großer Freude empfangen.'],
  ich:{
   jung:['Ehrlich, einige meiner liebsten Erinnerungen sind unsere Weihnachtsabende. Das Essen, das Gelächter, die Geschenke, die keiner wirklich gebraucht hat – einfach schön.'],
   mittel:['[Weißt du|Wissen Sie|Wisst ihr] noch, wie es an Weihnachten immer war? Das ganze Haus duftete, alle saßen beisammen, und es wurde bis spät in die Nacht gelacht. Diese Abende gehören zu meinen liebsten Erinnerungen.'],
   alt:['Ich denke oft an die vielen Weihnachtsfeste, die wir gemeinsam verbracht haben: der festlich gedeckte Tisch, das gute Geschirr, die ganze Familie beisammen. Diese Stunden sind mir bis heute kostbar.']}},
 wendung:{
  jung:[{t:'Aber mal ehrlich: Unsere Treffen liefen immer gleich. [Du hattest|Sie hatten|Ihr hattet] Spaß. Ich lag {ort}. {hitze}',h:'frech'},
   {t:'Nur eins hat mich immer ein bisschen gestört: [Du warst|Sie waren|Ihr wart] danach immer so satt und glücklich. Und ich? Ich war … na ja. Weg.',h:'sanft'}],
  mittel:['Aber ich muss ehrlich sein: Unsere Treffen waren für mich immer ein wenig einseitig. [Du warst|Sie waren|Ihr wart] hinterher satt und zufrieden. Und ich? Ich lag da. Meistens {neben}.',
   'Nur eines hat mir all die Jahre auf dem Herzen gelegen: Während [du|Sie|ihr] gemütlich am Tisch [saßt|saßen|saßt], war mir ziemlich warm. Zu warm, um ehrlich zu sein.'],
  alt:['Doch ich will offen sein: Unsere Begegnungen waren für mich stets etwas einseitig. [Du hast|Sie haben|Ihr habt] gespeist und gelacht, und ich lag die ganze Zeit {ort}, später {neben}.',
   'Eines muss ich jedoch ansprechen, auch wenn es mir nicht leichtfällt: So herzlich [du|Sie|ihr] mich stets empfangen [hast|haben|habt], so wenig hatte ich selbst jemals von unseren Festen.'],
  ich:{
   jung:['Aber dieses Jahr will ich was anders machen. Etwas, das mir schon ziemlich lange im Kopf rumgeht.'],
   mittel:['Dieses Jahr möchte ich aber etwas anders machen. Etwas, das mir schon lange auf dem Herzen liegt.'],
   alt:['In diesem Jahr möchte ich jedoch etwas ändern, und es liegt mir sehr am Herzen, dass [du|Sie|ihr] es von mir persönlich [erfährst|erfahren|erfahrt].']}},
 reveal:{
  jung:[{t:'Ja, genau. Ich bin’s: {art}. {D} vom letzten Jahr. Und vom Jahr davor. Okay, nicht exakt {dies}.',h:'sanft'},
   {t:'Plot-Twist: Ich bin’s. {Art}. Überraschung! [Lies|Lesen Sie|Lest] den Anfang ruhig noch mal, jetzt ergibt alles Sinn.',h:'frech'}],
  mittel:['Vielleicht [ahnst du|ahnen Sie|ahnt ihr] es schon: Ich bin’s – {art}. {D} vom letzten Weihnachtsfest. Und vom Fest davor. Na gut, nicht ganz genau {dies}.',
   'Zeit, dass ich mich zu erkennen gebe: Ich bin {art}. Ja, wirklich. [Du kannst|Sie können|Ihr könnt] {den} ruhig noch mal von vorn lesen.'],
  alt:['Ich nehme an, [du ahnst|Sie ahnen|ihr ahnt] inzwischen, wer [dir|Ihnen|euch] hier schreibt. Gestatten: {art}. Seit Jahrzehnten fester Bestandteil [deines|Ihres|eures] Weihnachtsfestes.',
   'Es ist an der Zeit, mich zu erkennen zu geben: Hier schreibt [dir|Ihnen|euch] {art}. Ja, genau {d}, {d} jedes Jahr auf [deinem|Ihrem|eurem] Festtagsteller lag.'],
  ich:{
   jung:['Ich fänd’s schön, wenn für unser Fest dieses Jahr keine Tiere sterben müssten. Keine Gans, kein Karpfen, kein Würstchen.'],
   mittel:['Ich wünsche mir, dass für unser Weihnachtsfest keine Tiere mehr sterben müssen – weder die Gans noch der Karpfen noch die Würstchen.'],
   alt:['Ich habe für mich entschieden, dass für unser Fest der Liebe keine Tiere mehr ihr Leben lassen sollen, und ich würde mich freuen, wenn wir das gemeinsam so halten.']}},
 bitte:{
  jung:['Deshalb hab ich eine Bitte: [Lass|Lassen Sie|Lasst] mich dieses Jahr einfach weg. Mich und meine Kumpels – {freunde}. Wir würden Weihnachten so gern auch mal … erleben.',
   'Mein Wunsch ans Christkind – und an [dich|Sie|euch]: Dieses Jahr bitte ohne mich auf dem Teller. Ich wär so gern einfach mal Gast statt Hauptgang.'],
  mittel:['Darum habe ich eine Bitte: [Lass|Lassen Sie|Lasst] mich dieses Jahr einfach weg. Nicht nur mich, sondern auch {freunde}. Wir würden Weihnachten so gern einmal selbst erleben.',
   'Mein einziger Weihnachtswunsch ist deshalb ganz bescheiden: Ich möchte dieses Jahr nicht auf [deinem|Ihrem|eurem] Teller liegen. Und {freundeN} übrigens auch nicht.'],
  alt:['Daher erlaube ich mir eine Bitte, die mir sehr am Herzen liegt: [Lass|Lassen Sie|Lasst] mich in diesem Jahr leben – mich und all die anderen Tiere, die sonst auf den Festtagstellern landen.',
   'Mein Wunsch zum Fest ist bescheiden: ein Weihnachten, an dem niemand von uns Tieren auf dem Tisch liegen muss. Nicht ich, und auch nicht {freundeN}.'],
  ich:{
   jung:['Deshalb wünsch ich mir zu Weihnachten nur eins: dass wir dieses Jahr zusammen feiern, ohne dass dafür jemand auf dem Teller landet.'],
   mittel:['Darum habe ich nur einen Weihnachtswunsch: dass wir dieses Jahr gemeinsam ein Fest feiern, für das kein Tier leiden muss.'],
   alt:['Daher habe ich nur einen Wunsch zum Fest: dass wir es in diesem Jahr gemeinsam so feiern, dass kein Lebewesen dafür leiden muss.']}},
 menue:{
  jung:['Und keine Panik, verhungern muss keiner: Ich hab aus sicherer Quelle gehört, dass das Weihnachtsessen dieses Jahr vegan wird.« Es gibt {menu}.» Ehrlich, mich vermisst da niemand.'],
  mittel:['Und damit niemand hungrig bleibt: Wie ich aus sicherer Quelle erfahren habe, wird das Weihnachtsmenü dieses Jahr komplett vegan.« Es gibt {menu}.» Ich bin sicher, [du wirst|Sie werden|ihr werdet] mich nicht vermissen.'],
  alt:['[Sei|Seien Sie|Seid] unbesorgt, hungrig wird niemand bleiben. Wie mir zugetragen wurde, wird das Festessen in diesem Jahr vegan sein.« Es gibt {menu}.» Ich bin überzeugt, es wird [dir|Ihnen|euch] vorzüglich schmecken.'],
  ich:{
   jung:['Darum wird unser Weihnachtsessen dieses Jahr vegan.« Es gibt {menu}.» Versprochen: Da fehlt nichts.'],
   mittel:['Deshalb wird unser Weihnachtsmenü dieses Jahr komplett vegan.« Es gibt {menu}.» Ich verspreche [dir|Ihnen|euch], es wird ein richtiges Festessen.'],
   alt:['Darum wird unser Festessen in diesem Jahr vegan sein.« Es gibt {menu}.» [Sei|Seien Sie|Seid] gewiss: Es wird an nichts fehlen.']}},
 danach:{
  jung:['Und wenn’s [dir|Ihnen|euch] schmeckt: [Probier’s|Probieren Sie es|Probiert’s] doch auch nach den Feiertagen öfter mal ohne uns Tiere. Wir würden uns echt freuen.'],
  mittel:['Und wenn es [dir|Ihnen|euch] schmeckt, [magst du|mögen Sie|mögt ihr] es ja auch nach Weihnachten öfter mal ohne uns Tiere versuchen. Wir würden uns riesig freuen.'],
  alt:['Und sollte es [dir|Ihnen|euch] munden, so [denk|denken Sie|denkt] doch auch im neuen Jahr hin und wieder an uns Tiere – und [lass|lassen Sie|lasst] den Braten einfach weg. Wir wären [dir|Ihnen|euch] von Herzen dankbar.'],
  ich:{
   jung:['Und wenn’s [dir|Ihnen|euch] schmeckt: [Probier’s|Probieren Sie es|Probiert’s] doch auch nach den Feiertagen öfter mal ohne Tier auf dem Teller. Ich würd mich echt freuen.'],
   mittel:['Und wenn es [dir|Ihnen|euch] schmeckt, [magst du|mögen Sie|mögt ihr] es ja auch nach Weihnachten öfter mal ohne Fleisch versuchen. Darüber würde ich mich sehr freuen.'],
   alt:['Und sollte es [dir|Ihnen|euch] schmecken, wäre es schön, wenn [du|Sie|ihr] es auch im neuen Jahr hin und wieder ohne Fleisch versuchen [würdest|würden|würdet].']}},
 gruss:{
  jung:['Frohe Weihnachten und bis ganz bald,',{t:'[Fühl dich|Fühlen Sie sich|Fühlt euch] gedrückt – aber bitte nicht gebraten,',h:'frech',w:'tier'},'Ganz liebe Grüße,'],
  mittel:['In alter Freundschaft,','Mit herzlichen Weihnachtsgrüßen,'],
  alt:['In alter Verbundenheit,','Mit den besten Wünschen für ein friedvolles Fest,']},
 ps:{
  jung:['Ja, ich steck dahinter. Das mit dem veganen Essen ist aber ernst gemeint, und ich freu mich riesig auf [dich|Sie|euch]!','Keine Sorge, der Brief ist von mir. Das vegane Essen gibt’s trotzdem wirklich.'],
  mittel:['Keine Sorge, der Brief ist von mir. Das vegane Weihnachtsmenü ist aber ernst gemeint, und ich freue mich sehr auf [dich|Sie|euch].','Ja, die Zeilen sind von mir. Und ja, das Menü wird tatsächlich vegan. Ich freu mich auf [dich|Sie|euch]!'],
  alt:['Selbstverständlich stammen diese Zeilen von mir. Das vegane Festessen ist jedoch ernst gemeint, und ich freue mich sehr auf [dich|Sie|euch].']},
 psanon:{
  jung:['Der Brief kommt natürlich von jemandem, der [dich|Sie|euch] sehr gern hat. Das vegane Essen ist trotzdem ernst gemeint.'],
  mittel:['Der Brief kommt natürlich von jemandem, der [dich|Sie|euch] sehr gern hat. Das vegane Menü ist trotzdem ernst gemeint.'],
  alt:['Diese Zeilen stammen selbstverständlich von jemandem, der [dich|Sie|euch] sehr schätzt. Das vegane Festessen ist dennoch ernst gemeint.']}
};
const SUBJ={
 jung:['[Rate mal, wer dir schreibt|Raten Sie mal, wer Ihnen schreibt|Ratet mal, wer euch schreibt]','Post vom Festtagstisch','Wir sehen uns an Weihnachten'],
 mittel:['Post von {von}','Wir sehen uns an Weihnachten','Ein paar Zeilen vor dem Fest'],
 alt:['Ein paar Zeilen vor dem Fest','Weihnachtliche Grüße von {von}','Zeilen zum Fest']
};
const LABELS={anrede:'Anrede',einstieg:'Einstieg wie unter alten Bekannten',erinnerung:'Gemeinsame Erinnerungen',hinweis:'Versteckte Anspielung',wendung:'Die Wendung',reveal:'Die Enthüllung',bitte:'Die Bitte',menue:'Veganes Weihnachtsmenü',danach:'Auch nach Weihnachten',gruss:'Grußformel',sig:'Unterschrift',ps:'PS mit Auflösung & Rezeptbuch'};
const ORDER=Object.keys(LABELS);
const MUST=['anrede','reveal','menue','sig'];
const BODY=['einstieg','erinnerung','hinweis','wendung','reveal','bitte','menue','danach'];
const PRESETS={oma:{age:'alt',mode:'du',humor:'sanft'},eltern:{age:'mittel',mode:'du',humor:'sanft'},jung:{age:'jung',mode:'du',humor:'frech'},familie:{age:'mittel',mode:'ihr',gen:'g',humor:'sanft'},formell:{age:'alt',mode:'Sie',humor:'sanft'}};
const FONTS={caveat:{f:"'Caveat',cursive",s:25,min:15,lh:1.3},dancing:{f:"'Dancing Script',cursive",s:22,min:13,lh:1.42},apple:{f:"'Homemade Apple',cursive",s:16.5,min:10.5,lh:1.95}};

const DEF={p:'oma',name:'Opa Heinz',gen:'m',mode:'du',age:'alt',humor:'sanft',snd:'gans',tname:'',abs:'',ort:'',menu:MENU,qr:true,xmas:true,hand:'0',font:'caveat',ink:'blau',to:'',subj:0,tab:'brief',on:{},pick:{},edit:{}};
const clone=o=>JSON.parse(JSON.stringify(o));
let S=clone(DEF);
let unlocked=false, skipped=false;
const LS={get:k=>{try{return localStorage.getItem(k)}catch(e){return null}},set:(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}}};
unlocked=LS.get(NL_DONE)==='1';

/* ---------- Text erzeugen ---------- */
const cap=x=>x?x[0].toUpperCase()+x.slice(1):x;
const list=a=>a.length>1?a.slice(0,-1).join(', ')+' und '+a.at(-1):a[0]||'';
function ctx(kind){
 const T=TIERE[S.snd], g=T?T.g:'m', mi={du:0,Sie:1,ihr:2}[S.mode]??0;
 const fr=FR_ORDER.filter(k=>k!==S.snd).slice(0,3);
 return {mi,kind,tier:!!T,
  n:S.name.trim()||'…',Lieb:S.gen==='m'?'Lieber':'Liebe',Teuer:S.gen==='m'?'Teurer':'Teure',
  art:T?ART[g]+' '+T.tier:'',Art:T?cap(ART[g])+' '+T.tier:'',D:cap(ART[g]),d:ART[g],dies:DIES[g],
  ort:T?.ort||'',hitze:T?.hitze||'',neben:T?.neben||'',
  freunde:list(fr.map(k=>TIERE[k].akk)),freundeN:list(fr.map(k=>TIERE[k].nom)),
  menu:S.menu.trim().replace(/[.\s]+$/,''),url:BOOK_URL,
  echt:kind==='mail'?'Eine richtig lange Nachricht!':'Ein echter Brief!',
  dieser:kind==='mail'?'diese Nachricht erreicht':'dieser Brief erreicht',
  den:kind==='mail'?'die Nachricht':'den Brief',
  von:T?(g==='f'?'einer alten Freundin':'einem alten Freund'):'mir'};
}
function fill(t,c){
 return t.replace(/«([^»]*)»/g,(m,x)=>c.menu?x:'')
  .replace(/\[([^\]]+)\]/g,(m,x)=>{const p=x.split('|');return p[c.mi]??p.at(-1)})
  .replace(/\{(\w+)\}/g,(m,k)=>c[k]??'');
}
function variants(b,c){
 if(b==='hinweis') return TIERE[S.snd]?.hin||[];
 let d=B[b]; if(!d) return [];
 if(!c.tier&&d.ich) d=d.ich;
 const a=(d[S.age]||[]).filter(v=>!v.w||v.w===(c.tier?'tier':'ich'));
 const h=a.filter(v=>!v.h||v.h===S.humor);
 return (h.length?h:a).map(v=>typeof v==='string'?v:v.t);
}
const pickOf=(b,a)=>a[(S.pick[b]||0)%a.length];
function gen(b,c){
 if(b==='sig'){ if(!c.tier) return S.abs.trim()||'…'; const T=TIERE[S.snd]; return POSS[T.g][c.mi]+' '+T.tier+(S.tname.trim()?' '+S.tname.trim():''); }
 if(b==='hinweis'&&!c.tier) return null;
 if(b==='ps') return psText(c);
 const a=variants(b,c); if(!a.length) return null;
 return fill(pickOf(b,a),c);
}
function psText(c){
 const book=c.kind==='mail'||S.qr;
 const tail=book?fill(c.kind==='mail'?' Rezeptideen fürs Festessen [findest du|finden Sie|findet ihr] im veganen Weihnachts-Rezeptbuch: {url}':' Rezeptideen fürs Festessen [findest du|finden Sie|findet ihr] im veganen Weihnachts-Rezeptbuch – einfach den QR-Code scannen.',c):'';
 const abs=S.abs.trim();
 if(c.tier){
  if(abs) return 'PS von '+abs+': '+fill(pickOf('ps',variants('ps',c)),c)+tail;
  return 'PS: '+fill(pickOf('ps',variants('psanon',c)),c)+tail;
 }
 return tail?'PS:'+tail:null;
}
function compose(kind){
 const c=ctx(kind), out=[];
 for(const b of ORDER){
  if(S.on[b]===false&&!MUST.includes(b)) continue;
  const g=gen(b,c); if(g==null) continue;
  out.push({b,text:S.edit[b]??g});
 }
 return out;
}

/* ---------- Dekoration (SVG) ---------- */
function rng(a){return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const DEFS='<defs><radialGradient id="r" cx=".35" cy=".32" r=".75"><stop offset="0" stop-color="#ff7a8a"/><stop offset=".45" stop-color="#c8102e"/><stop offset="1" stop-color="#6e0715"/></radialGradient><radialGradient id="o" cx=".35" cy=".32" r=".75"><stop offset="0" stop-color="#fff6c2"/><stop offset=".45" stop-color="#EBD75A"/><stop offset="1" stop-color="#8a7514"/></radialGradient></defs>';
function garland(w,swags,y0,dip,pal,seed,full){
 const r=rng(seed), sw=w/swags, Y=x=>y0+dip*Math.sin(Math.PI*(((x%sw)+sw)%sw)/sw);
 let s='',d='M -12 '+Y(-12).toFixed(1);
 for(let x=-8;x<=w+12;x+=6) d+=' L '+x+' '+Y(x).toFixed(1);
 s+=`<path d="${d}" stroke="${pal[0]}" stroke-width="16" fill="none" stroke-linecap="round"/><g stroke-width="2.1" stroke-linecap="round">`;
 for(let x=-10;x<=w+10;x+=2.6){const y=Y(x);for(let k=0;k<4;k++){const a=r()*Math.PI*2,L=8+r()*13,y1=y+(r()-.5)*7;s+=`<line x1="${x.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(x+Math.cos(a)*L).toFixed(1)}" y2="${(y1+Math.sin(a)*L*.75).toFixed(1)}" stroke="${pal[1+(r()*3|0)]}"/>`}}
 s+='</g>';
 const ball=(x,len,rad,g)=>{const y=Y(x)+4,y2=y+len;return `<line x1="${x}" y1="${y}" x2="${x}" y2="${y2}" stroke="#a8862a" stroke-width="1.2"/><rect x="${x-3.5}" y="${y2-2}" width="7" height="5" rx="1" fill="#c9a227"/><circle cx="${x}" cy="${y2+rad+2}" r="${rad}" fill="url(#${g})"/><ellipse cx="${x-rad*.38}" cy="${y2+rad*.62+2}" rx="${rad*.22}" ry="${rad*.14}" fill="#fff" opacity=".7"/>`};
 const bow=x=>{const y=Y(x)+2;return `<path d="M${x} ${y} C${x-24} ${y-20} ${x-28} ${y+10} ${x} ${y}Z M${x} ${y} C${x+24} ${y-20} ${x+28} ${y+10} ${x} ${y}Z" fill="#b5122b"/><path d="M${x-2} ${y} L${x-12} ${y+30} L${x-5} ${y+26} Z M${x+2} ${y} L${x+11} ${y+31} L${x+4} ${y+27} Z" fill="#8f0e22"/><circle cx="${x}" cy="${y}" r="5" fill="#d21a37"/>`};
 for(let i=0;i<swags;i++){
  const x0=i*sw;
  s+=ball(x0+sw*.5,full?26:14,full?13:9,i%2?'o':'r');
  if(full){s+=ball(x0+sw*.24,10,8,i%2?'r':'o');s+=ball(x0+sw*.76,14,9,i%2?'r':'o')}
  if(i>0) s+=bow(x0);
 }
 return s;
}
function holly(x,y,k){
 const leaf=a=>{let p='M0 0';const n=4,L=46*k,W=17*k;for(let i=1;i<=n;i++){const u=i/n;p+=` Q${((i-.5)/n*L).toFixed(1)} ${(-W*Math.sin(Math.PI*(i-.5)/n)*.5).toFixed(1)} ${(u*L).toFixed(1)} ${(i<n?-W*Math.sin(Math.PI*u):0).toFixed(1)}`}for(let i=n-1;i>=0;i--){const u=i/n;p+=` Q${((i+.5)/n*L).toFixed(1)} ${(W*Math.sin(Math.PI*(i+.5)/n)*.5).toFixed(1)} ${(u*L).toFixed(1)} ${(i>0?W*Math.sin(Math.PI*u):0).toFixed(1)}`}
  return `<g transform="translate(${x} ${y}) rotate(${a})"><path d="${p}Z" fill="#147D77"/><path d="M0 0 L${L} 0" stroke="#0A4A4A" stroke-width="1.4"/></g>`};
 return leaf(-160)+leaf(-115)+leaf(-25)+[[0,-2],[9,5],[-8,6]].map(([a,b])=>`<circle cx="${x+a*k}" cy="${y+b*k}" r="${6.5*k}" fill="url(#r)"/>`).join('');
}
function flake(x,y,s){return `<g stroke="#8fb3cf" stroke-width="1.3" stroke-linecap="round" opacity=".55">${[0,60,120].map(a=>{const c=Math.cos(a*Math.PI/180)*s,d=Math.sin(a*Math.PI/180)*s;return `<line x1="${(x-c).toFixed(1)}" y1="${(y-d).toFixed(1)}" x2="${(x+c).toFixed(1)}" y2="${(y+d).toFixed(1)}"/>`}).join('')}</g>`}
const svgSrc=s=>'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(s);
const GREENS=['#0A4A4A','#147D77','#29A579','#1C6B4E'];
const PAPER_DECO=(()=>{const r=rng(7);let fl='';for(let i=0;i<16;i++){const left=i%2===0;fl+=flake(left?30+r()*30:734+r()*30,190+r()*820,5+r()*5)}
 return svgSrc(`<svg xmlns="http://www.w3.org/2000/svg" width="794" height="1123" viewBox="0 0 794 1123">${DEFS}<rect x="20" y="20" width="754" height="1083" fill="none" stroke="#c9a227" stroke-width="1.4"/><rect x="26" y="26" width="742" height="1071" fill="none" stroke="#c9a227" stroke-width=".6"/>${fl}${garland(794,2,24,40,GREENS,11,true)}${holly(712,1058,1)}</svg>`)})();
document.documentElement.style.setProperty('--garland','url("'+svgSrc(`<svg xmlns="http://www.w3.org/2000/svg" width="400" height="90" viewBox="0 0 400 90">${DEFS}${garland(400,1,12,30,['#083838','#29A579','#4cc090','#147D77'],5,false)}</svg>`)+'")');


/* ---------- QR ---------- */
let QR='';
try{qrcode.stringToBytes=qrcode.stringToBytesFuncs['UTF-8'];const q=qrcode(0,'M');q.addData(BOOK_URL);q.make();QR=q.createDataURL(6,2)}catch(e){}

/* ---------- Brief ---------- */
const paper=$('#wb-paper');
const el=(t,cls,txt)=>{const e=document.createElement(t);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e};
function renderLetter(){
 const F=FONTS[S.font]||FONTS.caveat, hand=S.hand==='1';
 paper.className='wb-paper'+(S.xmas?' xmas':'')+(hand?' hand':'');
 paper.style.setProperty('--script',F.f);
 paper.style.setProperty('--inkc',S.ink==='schwarz'?'#1d1d1f':'#1f3f8f');
 paper.replaceChildren();
 if(S.xmas){const i=el('img','deco');i.src=PAPER_DECO;i.alt='';paper.append(i)}
 if(!unlocked){
  const w=el('img','wm');w.src=WBC.logo;w.alt='';paper.append(w);
  const f=el('div','tivfoot');const l=el('img');l.src=WBC.logo;l.alt='This Is Vegan';f.append(l,document.createTextNode('this-is-vegan.com'));paper.append(f);
 }
 const c=el('div','content');
 const date=new Date().toLocaleDateString('de-DE',{day:'numeric',month:'long',year:'numeric'});
 c.append(el('p','date',(S.ort.trim()?S.ort.trim()+', ':'')+date));
 for(const it of compose('letter')){
  const cls={anrede:'salut',gruss:'closing',sig:'sig',ps:'ps'}[it.b]||'';
  const p=el('p',cls,it.text);p.dataset.b=it.b;p.contentEditable='true';p.spellcheck=false;
  if(it.b==='sig') p.style.fontSize=(hand?1.45:F.s*1.4/16)+'em';
  c.append(p);
 }
 if(S.qr&&QR){
  const q=el('div','qr'),i=el('img');i.src=QR;i.alt='QR-Code zum Rezeptbuch';
  const t=el('div');t.append(el('b',null,'Veganes Weihnachts-Rezeptbuch'),document.createTextNode('Rezepte für ein Fest ohne Tierleid'));q.append(i,t);c.append(q);
 }
 paper.append(c);
 fit();
}
function fit(){
 const c=paper.querySelector('.content'); if(!c) return;
 const F=FONTS[S.font]||FONTS.caveat, hand=S.hand==='1';
 let fs=hand?F.s:16; const min=hand?F.min:11;
 c.style.lineHeight=hand?String(F.lh):'';
 c.style.fontSize=fs+'px';
 while(c.scrollHeight>c.clientHeight+1&&fs>min){fs-=.5;c.style.fontSize=fs+'px'}
 $('#wb-over').hidden=!(fs<=(hand?F.min+1:12));
}

/* ---------- E-Mail ---------- */
function mailParts(){
 const it=compose('mail'), get=b=>{const x=it.find(y=>y.b===b);return x?x.text:''};
 return {an:get('anrede'),body:it.filter(x=>BODY.includes(x.b)).map(x=>x.text),gruss:get('gruss'),sig:get('sig'),ps:get('ps')};
}
const CREDIT='Erstellt mit dem Weihnachtsbrief-Generator von This Is Vegan';
function mailText(){const m=mailParts();return [m.an,...m.body,(m.gruss?m.gruss+'\n':'')+(m.sig||''),m.ps,unlocked?'':'--\n'+CREDIT+': '+WBC.self].filter(Boolean).join('\n\n')}
function subject(){const a=SUBJ[S.age]||SUBJ.mittel;return fill(a[S.subj%a.length],ctx('mail'))}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* Nur für die Zwischenablage (Mailprogramme brauchen Inline-Styles), wird nie in diese Seite eingefügt. */
function mailHTML(){
 const ST='sty'+'le', P=t=>`<p ${ST}="margin:0 0 14px">${esc(t).replace(/\n/g,'<br>')}</p>`;
 let ps=m=>m?esc(m).replace(esc(BOOK_URL),`<a href="${BOOK_URL}" ${ST}="color:#147D77">${esc(BOOK_URL)}</a>`):'';
 const m=mailParts();
 const inner=[m.an&&P(m.an),...m.body.map(P),m.gruss&&`<p ${ST}="margin:22px 0 2px">${esc(m.gruss)}</p>`,m.sig&&`<p ${ST}="margin:0 0 18px;font-family:'Dancing Script','Brush Script MT',cursive;font-size:28px;color:${S.ink==='schwarz'?'#1d1d1f':'#1f3f8f'}">${esc(m.sig)}</p>`,m.ps&&`<p ${ST}="margin:0;font-size:15px">${ps(m.ps)}</p>`,!unlocked&&`<p ${ST}="margin:22px 0 0;font-family:Arial,sans-serif;font-size:12px;color:#5B6F6B">${CREDIT} · <a href="${WBC.self}" ${ST}="color:#5B6F6B">tools.this-is-vegan.com</a></p>`].filter(Boolean).join('');
 const base='font-family:Georgia,serif;font-size:16px;line-height:1.6;color:#1f2421';
 return S.xmas
  ?`<div ${ST}="max-width:600px;${base}"><div ${ST}="background:#0A4A4A;color:#EBD75A;padding:14px 24px;border-radius:3px 3px 0 0;font-size:15px;letter-spacing:.5px">&#10022; Weihnachtspost &#10022;</div><div ${ST}="border:1px solid #e3e0d8;border-top:4px solid #b5122b;border-radius:0 0 3px 3px;padding:24px 26px;background:#fff">${inner}</div></div>`
  :`<div ${ST}="max-width:600px;${base}">${inner}</div>`;
}
function renderMail(){
 const m=mailParts(), t=$('#wb-mtxt'); t.replaceChildren();
 t.append(document.createTextNode([m.an,...m.body].filter(Boolean).join('\n\n')+'\n\n'+(m.gruss||'')));
 t.append(el('span','sg',m.sig||''));
 if(m.ps) t.append(document.createTextNode(m.ps));
 if(!unlocked) t.append(el('span','credit',CREDIT+' · tools.this-is-vegan.com'));
 $('#wb-mband').hidden=!S.xmas;
 $('#wb-subj').textContent=subject();
 $('#wb-mailto').href='mailto:'+encodeURIComponent(S.to.trim())+'?subject='+encodeURIComponent(subject())+'&body='+encodeURIComponent(mailText());
}

/* ---------- Bausteine ---------- */
function renderBlocks(){
 const c=ctx('letter'), box=$('#wb-blocks'); box.replaceChildren();
 for(const b of ORDER){
  const ok=b!=='hinweis'||c.tier, must=MUST.includes(b), on=S.on[b]!==false||must;
  const n=b==='sig'?0:b==='ps'?(c.tier?variants(S.abs.trim()?'ps':'psanon',c).length:0):variants(b,c).length;
  const row=el('div','wb-blk'+(ok&&on?'':' off'));
  const lab=el('label','wb-chk'), cb=el('input');cb.type='checkbox';cb.dataset.on=b;cb.checked=on;cb.disabled=must||!ok;
  lab.append(cb,el('span',null,LABELS[b]+(!ok?' (nur mit Tier)':'')));row.append(lab);
  if(S.edit[b]!=null){const r=el('button','wb-ed','Zurück');r.type='button';r.dataset.reset=b;r.title='Eigene Änderung verwerfen';row.append(r)}
  const mx=el('button','wb-ico');mx.type='button';mx.dataset.mix=b;mx.title='Andere Formulierung';mx.setAttribute('aria-label','Andere Formulierung für '+LABELS[b]);mx.disabled=!(n>1&&ok);
  mx.append(icon('wbi-mix'));row.append(mx);
  box.append(row);
 }
}
function icon(id){const NS='http://www.w3.org/2000/svg',s=document.createElementNS(NS,'svg'),u=document.createElementNS(NS,'use');s.setAttribute('class','ic');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');u.setAttribute('href','#'+id);s.append(u);return s}
function syncControls(){
 for(const g of $$('.wb-seg[data-k]')) for(const b of g.children) b.setAttribute('aria-pressed',String(String(S[g.dataset.k])===b.dataset.v));
 for(const b of $$('#wb-presets button')) b.setAttribute('aria-pressed',String(S.p===b.dataset.preset));
 for(const id of ['name','tname','abs','ort','menu','to']){const i=$('#wb-'+id);if(document.activeElement!==i&&i.value!==S[id])i.value=S[id]}
 $('#wb-qr').checked=S.qr;$('#wb-xmas').checked=S.xmas;
 $('#wb-tnameL').hidden=S.snd==='ich';
 for(const t of ['brief','mail','film']){$('#wb-t-'+t).setAttribute('aria-selected',String(S.tab===t));$('#wb-p-'+t).hidden=S.tab!==t}
 $('#wb-undo').disabled=!hist.length;
 const fn=$('#wb-free'); fn.replaceChildren();
 if(unlocked){fn.append(el('b',null,'Ohne Logo freigeschaltet.'),document.createTextNode(' Danke fürs Abonnieren!'))}
 else fn.append(document.createTextNode('Gratis mit kleinem Logo. Ohne Logo mit Newsletter-Anmeldung.'));
}
function render(){renderLetter();renderMail();renderBlocks();syncControls();scale();save()}

/* ---------- Skalierung ---------- */
const stage=$('#wb-stage');
function scale(){
 const w=stage.clientWidth; if(!w) return;
 let k=w/794; if(innerWidth>960) k=Math.min(k,(innerHeight-170)/1123); k=Math.max(.2,Math.min(k,1.1));
 paper.style.transform='scale('+k+')'; paper.style.left=Math.max(0,(w-794*k)/2)+'px'; stage.style.height=Math.ceil(1123*k)+'px';
}
if(window.ResizeObserver) new ResizeObserver(()=>scale()).observe(stage);
addEventListener('resize',scale);

/* ---------- Speichern & Rückgängig ---------- */
let hist=[], last='', tmr=0, edTmr=0;
function save(){LS.set(KEY,JSON.stringify(S))}
function commit(){const s=JSON.stringify(S);if(last&&s!==last){hist.push(last);if(hist.length>80)hist.shift()}last=s;$('#wb-undo').disabled=!hist.length}
const commitSoon=()=>{clearTimeout(tmr);tmr=setTimeout(commit,700)};
function change(fn){fn();render();commit();used()}
let usedOnce=false;
function used(){if(usedOnce)return;usedOnce=true;LS.set('tiv_tools_used','1')}

/* ---------- Ereignisse ---------- */
const root=$('#wb');
root.addEventListener('click',e=>{
 const t=e.target.closest('button'); if(!t) return;
 if(t.dataset.preset){change(()=>{Object.assign(S,PRESETS[t.dataset.preset]);if(S.mode!=='ihr'&&S.gen==='g')S.gen='m';S.p=t.dataset.preset});return}
 const seg=t.closest('.wb-seg[data-k]');
 if(seg){const k=seg.dataset.k,v=t.dataset.v;change(()=>{S[k]=v;
  if(k==='gen'){if(v==='g')S.mode='ihr';else if(S.mode==='ihr')S.mode='du'}
  if(k==='mode'){if(v==='ihr')S.gen='g';else if(S.gen==='g')S.gen='m'}
  if(['age','mode','humor','gen'].includes(k))S.p=''});return}
 if(t.dataset.mix){change(()=>{const b=t.dataset.mix;S.pick[b]=(S.pick[b]||0)+1;delete S.edit[b]});return}
 if(t.dataset.reset){change(()=>{delete S.edit[t.dataset.reset]});return}
 if(t.getAttribute('role')==='tab'){S.tab=t.id.slice(5);syncControls();save();scale()}
});
$('#wb-blocks').addEventListener('change',e=>{const b=e.target.dataset.on;if(b)change(()=>{S.on[b]=e.target.checked})});
for(const id of ['name','tname','abs','ort','menu','to']) $('#wb-'+id).addEventListener('input',e=>{S[id]=e.target.value;render();commitSoon();used()});
$('#wb-qr').addEventListener('change',e=>change(()=>{S.qr=e.target.checked}));
$('#wb-xmas').addEventListener('change',e=>change(()=>{S.xmas=e.target.checked}));
$('#wb-mix').addEventListener('click',()=>change(()=>{for(const b of ORDER)S.pick[b]=Math.floor(Math.random()*6);S.subj=Math.floor(Math.random()*6);S.edit={}}));
$('#wb-undo').addEventListener('click',()=>{if(!hist.length)return;last=hist.pop();S=JSON.parse(last);render()});
$('#wb-subjMix').addEventListener('click',()=>change(()=>{S.subj++}));
paper.addEventListener('input',e=>{
 const p=e.target.closest('[data-b]'); if(!p) return;
 S.edit[p.dataset.b]=p.innerText.replace(/\n$/,'');
 clearTimeout(edTmr);edTmr=setTimeout(()=>{fit();renderMail();renderBlocks();save();commit()},350);
});
paper.addEventListener('paste',e=>{e.preventDefault();document.execCommand('insertText',false,(e.clipboardData||window.clipboardData).getData('text/plain'))});

/* ---------- Kopieren ---------- */
const toastEl=$('#wb-toast');let toastT=0;
const toast=m=>{toastEl.textContent=m;toastEl.classList.add('show');clearTimeout(toastT);toastT=setTimeout(()=>toastEl.classList.remove('show'),3200)};
async function copy(txt,html){
 try{if(html&&window.ClipboardItem&&navigator.clipboard&&navigator.clipboard.write){await navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([html],{type:'text/html'}),'text/plain':new Blob([txt],{type:'text/plain'})})]);return true}}catch(e){}
 try{await navigator.clipboard.writeText(txt);return html?'plain':true}catch(e){}
 try{const a=el('textarea','wb-hold');a.value=txt;document.body.append(a);a.select();const ok=document.execCommand('copy');a.remove();if(ok)return html?'plain':true}catch(e){}
 return false;
}
$('#wb-cpHtml').addEventListener('click',async()=>{used();const r=await copy(mailText(),mailHTML());toast(r===true?'Mail mit Design kopiert. Jetzt im Mailprogramm einfügen.':r==='plain'?'Als Text kopiert, das Design ließ sich hier nicht mitnehmen.':'Kopieren ging nicht. Bitte den Text markieren und kopieren.')});
$('#wb-cpTxt').addEventListener('click',async()=>{used();toast(await copy(mailText())?'Text kopiert.':'Kopieren ging nicht. Bitte markieren und kopieren.')});
$('#wb-cpSubj').addEventListener('click',async()=>toast(await copy(subject())?'Betreff kopiert.':'Kopieren ging nicht.'));

/* ---------- PDF & Drucken ---------- */
const load=(src,g)=>window[g]?Promise.resolve():new Promise((ok,no)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=no;document.head.append(s)});
const fname=()=>('Weihnachtsbrief an '+(S.name.trim()||'dich')).replace(/[\\/:*?"<>|]+/g,'').slice(0,80)+'.pdf';
function cleanClone(){
 const cl=paper.cloneNode(true); cl.removeAttribute('id');
 cl.style.transform='none'; cl.style.left='0';
 cl.querySelectorAll('[contenteditable]').forEach(x=>x.removeAttribute('contenteditable'));
 return cl;
}
/* html2canvas baut die <style>-Blöcke im Klon neu, die CSP (nur per Hash) blockiert sie dort.
   Ein per CSSOM gebautes Stylesheet prüft die CSP nicht, also bekommt der Klon die Regeln so. */
function pageCSS(){return [...document.styleSheets].map(sh=>{try{return [...sh.cssRules].map(r=>r.cssText).join('\n')}catch(e){return ''}}).join('\n')}
function adoptCSS(doc){try{const sh=new doc.defaultView.CSSStyleSheet();sh.replaceSync(pageCSS());doc.adoptedStyleSheets=[sh]}catch(e){}}
async function makePDF(){
 const btn=$('#wb-pdf'), lbl=btn.querySelector('span'), old=lbl.textContent;
 btn.disabled=true; lbl.textContent='Wird erstellt …';
 let hold;
 try{
  await Promise.all([load(WBC.h2c,'html2canvas'),load(WBC.jspdf,'jspdf')]);
  if(document.fonts&&document.fonts.ready) await document.fonts.ready;
  hold=el('div','wb-hold'); hold.append(cleanClone()); document.body.append(hold);
  const cv=await html2canvas(hold.firstChild,{scale:2.5,backgroundColor:'#ffffff',logging:false,useCORS:true,onclone:adoptCSS});
  const pdf=new window.jspdf.jsPDF({unit:'mm',format:'a4',orientation:'portrait'});
  pdf.addImage(cv.toDataURL('image/jpeg',.92),'JPEG',0,0,210,297);
  pdf.save(fname());
  toast('PDF wird heruntergeladen.');
 }catch(err){toast('PDF konnte nicht erstellt werden. Bitte noch einmal versuchen.')}
 finally{if(hold)hold.remove();btn.disabled=false;lbl.textContent=old}
}
function doPrint(){
 const pr=el('div','wb-printroot'); pr.append(cleanClone()); document.body.append(pr);
 const done=()=>{pr.remove();removeEventListener('afterprint',done)};
 addEventListener('afterprint',done);
 const go=()=>{try{window.print()}catch(e){toast('Drucken ging hier nicht. Lade das PDF herunter und drucke es aus.')}setTimeout(()=>{if(pr.isConnected&&!matchMedia('print').matches)done()},1500)};
 const imgs=[...pr.querySelectorAll('img')].filter(i=>!i.complete);
 Promise.all(imgs.map(i=>new Promise(r=>{i.onload=i.onerror=r}))).then(()=>setTimeout(go,50));
}
let pending=null;
function gate(action){used();if(unlocked||skipped){action();return} pending=action; openSheet()}
$('#wb-pdf').addEventListener('click',()=>gate(makePDF));
$('#wb-print').addEventListener('click',()=>gate(doPrint));

/* ---------- Freischalten per Newsletter ---------- */
const sheet=$('#wbsheet'), scrim=$('#wbscrim'), form=$('#wbsheet-form');
let lastFocus=null;
function openSheet(){lastFocus=document.activeElement;$('#wbstep1').hidden=false;$('#wbstep2').hidden=true;sheet.hidden=false;scrim.hidden=false;setTimeout(()=>$('#wbsheet-mail').focus(),30)}
function closeSheet(){sheet.hidden=true;scrim.hidden=true;if(lastFocus&&lastFocus.focus)lastFocus.focus()}
function proceed(){closeSheet();const a=pending;pending=null;if(a)setTimeout(a,60)}
$('#wbsheet-x').addEventListener('click',()=>{pending=null;closeSheet()});
scrim.addEventListener('click',()=>{pending=null;closeSheet()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!sheet.hidden){pending=null;closeSheet()}});
sheet.addEventListener('keydown',e=>{if(e.key!=='Tab')return;const f=[...sheet.querySelectorAll('button,input:not([tabindex="-1"]),a[href]')].filter(x=>x.offsetParent);if(!f.length)return;const a=f[0],b=f[f.length-1];if(e.shiftKey&&document.activeElement===a){e.preventDefault();b.focus()}else if(!e.shiftKey&&document.activeElement===b){e.preventDefault();a.focus()}});
$('#wbsheet-skip').addEventListener('click',()=>{skipped=true;proceed()});
function unlock(){if(unlocked)return;unlocked=true;LS.set(NL_DONE,'1');render()}
form.addEventListener('submit',()=>{
 /* Das Formular geht in einem neuen Tab an Mailchimp (Double-Opt-in), hier wird nur freigeschaltet. */
 unlock();
 $('#wbstep1').hidden=true; $('#wbstep2').hidden=false;
 setTimeout(()=>$('#wbsheet-go').focus(),30);
});
$('#wbsheet-go').addEventListener('click',proceed);
/* Anmeldung über das allgemeine Newsletter-Fenster der Seite zählt genauso. */
const siteNl=document.getElementById('nlsheet-form');
if(siteNl) siteNl.addEventListener('submit',()=>setTimeout(unlock,50));

/* ---------- Start ---------- */
let saved=null; try{saved=JSON.parse(LS.get(KEY)||'null')}catch(e){}
if(saved&&typeof saved==='object') S=Object.assign(clone(DEF),saved,{tab:saved.tab||'brief'});
last=JSON.stringify(S);
render();
if(document.fonts&&document.fonts.ready) document.fonts.ready.then(()=>fit());
})();
