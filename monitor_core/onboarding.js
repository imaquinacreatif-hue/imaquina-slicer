/* Called only after a successful explicit acceptance, never while typing. */
'use strict';
function beginFirstPrinterSetup(previous,next,printers,open){
 if(previous?.noticeAccepted||next?.noticeAccepted!==true||(printers||[]).length||typeof open!=='function')return false;
 open();return true;
}
if(typeof module!=='undefined')module.exports={beginFirstPrinterSetup};
