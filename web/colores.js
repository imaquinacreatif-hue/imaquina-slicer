/* © 2026 Imaquina Creatif — Alebrije Slicer. AGPL-3.0-or-later. Licencia comercial: imaquinacreatif@gmail.com */
// 058: nombre de un color de filamento a partir de su RGB, para todas las marcas e impresoras.
// Paleta con los colores habituales de las gamas de los fabricantes (Bambu Lab, Prusament, Polymaker, eSun, SUNLU,
// Elegoo, Creality…) con su nombre en español, inglés y francés. Se elige el más cercano con CIEDE2000, que distingue
// bien azules, morados, verdes azulados y oliva (la distancia anterior, ΔE76, confundía el azul marino con morado).
// Solo da un nombre: no interviene en la asignación de ranuras (esa sigue usando colorDistance de app.js).
(()=>{
 const P=[
  // blancos, grises y negros
  ['#FFFFFF','Blanco','White','Blanc'],['#F4F1E8','Blanco hueso','Ivory white','Blanc ivoire'],['#E8E4D8','Marfil','Ivory','Ivoire'],
  ['#D1D3D5','Gris claro','Light grey','Gris clair'],['#A6A9AA','Plata','Silver','Argent'],['#8E9089','Gris','Grey','Gris'],
  ['#6B6E70','Gris medio','Mid grey','Gris moyen'],['#545454','Gris oscuro','Dark grey','Gris foncé'],['#3B3F45','Gris grafito','Graphite grey','Gris graphite'],
  ['#2B2B2D','Gris carbón','Charcoal','Anthracite'],['#151515','Negro','Black','Noir'],['#000000','Negro','Black','Noir'],
  ['#5B6579','Gris azulado','Blue grey','Gris bleuté'],['#7D8B8F','Gris pizarra','Slate grey','Gris ardoise'],['#9A9081','Gris piedra','Stone grey','Gris pierre'],
  // rojos y rosas
  ['#C12E1F','Rojo','Red','Rouge'],['#E72F1D','Rojo vivo','Bright red','Rouge vif'],['#9D2235','Rojo granate','Maroon red','Rouge bordeaux'],
  ['#6E1423','Burdeos','Burgundy','Bordeaux'],['#B22222','Rojo ladrillo','Brick red','Rouge brique'],['#DC143C','Carmesí','Crimson','Cramoisi'],
  ['#FF4F4F','Rojo coral','Coral red','Rouge corail'],['#FF7F6E','Coral','Coral','Corail'],['#F55A74','Rosa','Pink','Rose'],
  ['#E4435C','Rosa coral','Coral pink','Rose corail'],['#F7A8B8','Rosa claro','Light pink','Rose clair'],['#F9C9D3','Rosa pastel','Pastel pink','Rose pastel'],
  ['#E8ADAA','Rosa palo','Dusty pink','Vieux rose'],['#FF69B4','Rosa intenso','Hot pink','Rose vif'],['#EC008C','Magenta','Magenta','Magenta'],
  ['#D81B60','Fucsia','Fuchsia','Fuchsia'],['#C71585','Fucsia oscuro','Deep fuchsia','Fuchsia foncé'],['#B76E79','Oro rosa','Rose gold','Or rose'],
  // naranjas, marrones y beiges
  ['#FF6A13','Naranja','Orange','Orange'],['#FF8E16','Naranja calabaza','Pumpkin orange','Orange citrouille'],['#FFA040','Naranja claro','Light orange','Orange clair'],
  ['#E25822','Naranja fuego','Flame orange','Orange flamme'],['#CC5500','Naranja quemado','Burnt orange','Orange brûlé'],['#F4A460','Melocotón','Peach','Pêche'],
  ['#FFCBA4','Salmón claro','Light salmon','Saumon clair'],['#FA8072','Salmón','Salmon','Saumon'],['#B87333','Cobre','Copper','Cuivre'],
  ['#CD7F32','Bronce','Bronze','Bronze'],['#9D432C','Marrón rojizo','Reddish brown','Brun roux'],['#8B4513','Marrón','Brown','Marron'],
  ['#6F4E37','Café','Coffee brown','Brun café'],['#4B3621','Chocolate','Chocolate','Chocolat'],['#A0522D','Siena','Sienna','Terre de Sienne'],
  ['#C19A6B','Caramelo','Caramel','Caramel'],['#D2B48C','Arena','Sand','Sable'],['#E1C699','Madera clara','Light wood','Bois clair'],
  ['#966F33','Madera','Wood','Bois'],['#F7E6DE','Beige','Beige','Beige'],['#E8D5B5','Crema','Cream','Crème'],['#C8AD7F','Kaki claro','Light khaki','Kaki clair'],
  ['#8B7D5B','Kaki','Khaki','Kaki'],['#E2725B','Terracota','Terracotta','Terre cuite'],
  // amarillos y dorados
  ['#F4EE2A','Amarillo','Yellow','Jaune'],['#FCE300','Amarillo limón','Lemon yellow','Jaune citron'],['#FEC600','Amarillo girasol','Sunflower yellow','Jaune tournesol'],
  ['#FFD700','Amarillo oro','Golden yellow','Jaune d’or'],['#FFF5A0','Amarillo pastel','Pastel yellow','Jaune pastel'],['#E4BD68','Dorado','Gold','Doré'],
  ['#C9A227','Oro viejo','Old gold','Vieil or'],['#D4AF37','Oro','Metallic gold','Or'],['#E1AD01','Mostaza','Mustard','Moutarde'],['#F0E68C','Amarillo paja','Straw yellow','Jaune paille'],
  // verdes
  ['#00AE42','Verde','Green','Vert'],['#3F8E43','Verde muérdago','Mistletoe green','Vert gui'],['#2E7D32','Verde bosque','Forest green','Vert forêt'],
  ['#1B4D3E','Verde oscuro','Dark green','Vert foncé'],['#014421','Verde botella','Bottle green','Vert bouteille'],['#8EE53F','Verde lima','Lime green','Vert citron'],
  ['#A4D65E','Verde claro','Light green','Vert clair'],['#C5E3A5','Verde pastel','Pastel green','Vert pastel'],['#98FF98','Verde menta','Mint green','Vert menthe'],
  ['#00A86B','Verde jade','Jade green','Vert jade'],['#50C878','Verde esmeralda','Emerald green','Vert émeraude'],['#808000','Verde oliva','Olive green','Vert olive'],
  ['#847D48','Oliva oscuro','Dark olive','Olive foncé'],['#6B8E23','Verde musgo','Moss green','Vert mousse'],['#9CAF88','Verde salvia','Sage green','Vert sauge'],
  ['#4F7942','Verde helecho','Fern green','Vert fougère'],['#39FF14','Verde neón','Neon green','Vert fluo'],['#3EB489','Verde agua','Aqua green','Vert d’eau'],
  // azules verdosos y cianes
  ['#008080','Verde azulado','Teal','Bleu canard'],['#00B1B7','Turquesa','Turquoise','Turquoise'],['#40E0D0','Turquesa claro','Light turquoise','Turquoise clair'],
  ['#2DD4BF','Aguamarina','Aquamarine','Aigue-marine'],['#00CED1','Cian','Cyan','Cyan'],['#006D6F','Petróleo','Petrol blue','Bleu pétrole'],
  // azules
  ['#0000FF','Azul','Blue','Bleu'],['#0000CC','Azul intenso','Deep blue','Bleu profond'],['#3D3DFF','Azul eléctrico','Electric blue','Bleu électrique'],['#0000A0','Azul oscuro','Dark blue','Bleu foncé'],
  ['#0086D6','Azul cian','Cyan blue','Bleu cyan'],['#1976D2','Azul','Blue','Bleu'],['#0A2989','Azul real','Royal blue','Bleu roi'],
  ['#0055B8','Azul cobalto','Cobalt blue','Bleu cobalt'],['#000080','Azul marino','Navy blue','Bleu marine'],['#0D2C6C','Azul marino oscuro','Dark navy','Bleu marine foncé'],
  ['#191970','Azul medianoche','Midnight blue','Bleu nuit'],['#3B82F6','Azul brillante','Bright blue','Bleu vif'],['#64B5F6','Celeste','Sky blue','Bleu ciel'],
  ['#ADD8E6','Azul claro','Light blue','Bleu clair'],['#B3D9FF','Azul pastel','Pastel blue','Bleu pastel'],['#4682B4','Azul acero','Steel blue','Bleu acier'],
  ['#6495ED','Azul aciano','Cornflower blue','Bleu bleuet'],['#2A52BE','Azul cerúleo','Cerulean blue','Bleu céruléen'],['#4166F5','Azul ultramar','Ultramarine','Outremer'],
  ['#5D8AA8','Azul vaquero','Denim blue','Bleu jean'],['#1E3A5F','Azul índigo','Indigo blue','Bleu indigo'],['#1F2A44','Azul tinta','Ink blue','Bleu encre'],
  // morados y violetas
  ['#5E43B7','Morado','Purple','Violet'],['#482960','Morado índigo','Indigo purple','Violet indigo'],['#4B0082','Índigo','Indigo','Indigo'],
  ['#7B1FA2','Morado intenso','Deep purple','Violet profond'],['#8A2BE2','Violeta','Violet','Violet vif'],['#9370DB','Morado medio','Medium purple','Violet moyen'],
  ['#7A5CD6','Lavanda','Lavender','Lavande'],['#B57EDC','Lavanda claro','Light lavender','Lavande claire'],['#D8BFD8','Lila','Lilac','Lilas'],
  ['#C8A2C8','Malva','Mauve','Mauve'],['#DA70D6','Orquídea','Orchid','Orchidée'],['#8E4585','Ciruela','Plum','Prune'],['#5D3954','Berenjena','Aubergine','Aubergine'],
  ['#6F2DA8','Uva','Grape','Raisin'],['#E0B0FF','Morado pastel','Pastel purple','Violet pastel'],
 ];
 // Conversión sRGB → CIELAB (D65) y CIEDE2000.
 const lab=hex=>{const v=[1,3,5].map(i=>parseInt(hex.substr(i,2),16)/255).map(c=>c>.04045?((c+.055)/1.055)**2.4:c/12.92);
  const x=(v[0]*.4124+v[1]*.3576+v[2]*.1805)/.95047,y=v[0]*.2126+v[1]*.7152+v[2]*.0722,z=(v[0]*.0193+v[1]*.1192+v[2]*.9505)/1.08883,f=t=>t>.008856?Math.cbrt(t):7.787*t+16/116;
  return [116*f(y)-16,500*(f(x)-f(y)),200*(f(y)-f(z))]};
 const rad=Math.PI/180;
 function de2000([L1,a1,b1],[L2,a2,b2]){const C1=Math.hypot(a1,b1),C2=Math.hypot(a2,b2),Cm=(C1+C2)/2,G=.5*(1-Math.sqrt(Cm**7/(Cm**7+25**7)));
  const a1p=(1+G)*a1,a2p=(1+G)*a2,C1p=Math.hypot(a1p,b1),C2p=Math.hypot(a2p,b2),h=(b,a)=>{if(!b&&!a)return 0;const d=Math.atan2(b,a)/rad;return d<0?d+360:d},h1p=h(b1,a1p),h2p=h(b2,a2p);
  const dL=L2-L1,dC=C2p-C1p;let dh=0;if(C1p*C2p){dh=h2p-h1p;if(dh>180)dh-=360;else if(dh<-180)dh+=360}const dH=2*Math.sqrt(C1p*C2p)*Math.sin(dh*rad/2);
  const Lm=(L1+L2)/2,Cmp=(C1p+C2p)/2;let hm=h1p+h2p;if(C1p*C2p){hm=Math.abs(h1p-h2p)>180?(h1p+h2p<360?(h1p+h2p+360)/2:(h1p+h2p-360)/2):(h1p+h2p)/2}
  const T=1-.17*Math.cos((hm-30)*rad)+.24*Math.cos(2*hm*rad)+.32*Math.cos((3*hm+6)*rad)-.2*Math.cos((4*hm-63)*rad),SL=1+.015*(Lm-50)**2/Math.sqrt(20+(Lm-50)**2),SC=1+.045*Cmp,SH=1+.015*Cmp*T;
  const RT=-2*Math.sqrt(Cmp**7/(Cmp**7+25**7))*Math.sin(60*Math.exp(-(((hm-275)/25)**2))*rad);
  return Math.sqrt((dL/SL)**2+(dC/SC)**2+(dH/SH)**2+RT*(dC/SC)*(dH/SH))}
 const LABS=P.map(p=>lab(p[0]));
 function colorName(hex,lang){if(!/^#[0-9a-f]{6}$/i.test(hex||''))return '';const l=lab(hex);let best=0,d=Infinity;LABS.forEach((x,i)=>{const v=de2000(l,x);if(v<d){d=v;best=i}});
  const k={es:1,en:2,fr:3}[lang||document.documentElement.lang]||1;return P[best][k]}
 window.ImaquinaColores={colorName,de2000:(a,b)=>de2000(lab(a),lab(b)),palette:P};
})();
