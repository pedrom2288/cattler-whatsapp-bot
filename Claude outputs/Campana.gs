// ============================================================================
//  CAMPAÑA DE SERVICIO · Rodeos                                v2 · 17/11/2026
// ============================================================================
//  Archivo NUEVO dentro del mismo proyecto de Apps Script de Rodeos
//  (Archivo → + → Script → nombre "Campana"). No reemplaza nada: usa las
//  funciones que ya están en Rodeos_v8 (leer_, norm_, cfg_, indices_,
//  tablaMensual_, bloqueDe_…) y deja la planilla en TRES hojas visibles:
//
//    · RESUMEN GENERAL  limpieza de vacas + campañas + movimiento del mes +
//                       existencias por bloque
//    · SERVICIO 26-27   una fila por rodeo, el ciclo en columnas
//    · VACAS A VENDER   la vaca no productiva, potrero por potrero, con kg,
//                       valor al precio del día y avance de ventas
//
//  Objetivo de la campaña 26-27: limpiar la vaca no productiva mientras la
//  vaca vale. VACAS A VENDER existe para eso.
//
//  REGLAS
//   1. La clave de cada fila es la LETRA del rodeo. No sale de FieldData: si
//      FieldData renombra un potrero, no se pierde nada de lo cargado a mano.
//   2. Las columnas amarillas son tuyas: el script nunca las escribe.
//   3. Vientres, largada, juntada, tacto y destete se llenan desde FieldData
//      solo si la celda está vacía o la había llenado el script. Cada valor
//      automático lleva una nota "Dato de FieldData" con de dónde salió. Si lo
//      corregís a mano, el script no lo vuelve a pisar.
//   4. No corrige nada en FieldData. Avisa en la columna ALERTA.
//
//  Fusión de rodeos: en la fila del rodeo que se absorbe escribís en
//  FUSIONADO EN la letra del que queda. Esa fila se congela (queda como
//  historia) y sus vientres se suman al denominador del % destete del otro.
// ============================================================================

var CAMP_PREFIJO='SERVICIO ';
var CAMP_RESUMEN='RESUMEN GENERAL';
var CAMP_VACAS='VACAS A VENDER';
var VAC_HDR=9, VAC_INI=10;
var VAC_CATS=['Vacas CUT','Vacas Rechazos','Vacas Vacias'];   // no productivas
var VAC_DECISION=['Vender ya','Terminar en feedlot','Retener (explicar en OBS)'];
var VAC_COLS=[
 {h:'POTRERO',w:190,o:'AUTO',f:'@'},{h:'CATEGORÍA',w:120,o:'AUTO',f:'@'},{h:'MOTIVO',w:200,o:'AUTO',f:'@'},
 {h:'CABEZAS',w:75,o:'AUTO',f:'#,##0'},{h:'KG/CAB',w:70,o:'AUTO',f:'#,##0'},{h:'KG TOTAL',w:90,o:'AUTO',f:'#,##0'},
 {h:'VALOR $',w:120,o:'AUTO',f:'$ #,##0'},{h:'ÚLT. NOTA DE CAMPO',w:280,o:'AUTO',f:'@'},
 {h:'DECISIÓN',w:160,o:'MAN',f:'@'},{h:'FECHA SALIDA',w:95,o:'MAN',f:'dd/mm/yyyy'},{h:'OBS',w:220,o:'MAN',f:'@'}
];
var VAC_ORDEN=['En feedlot (terminación)','Refugo · CUT','Rechazo','Vacía al tacto',
               'Vacía fuera de servicio','Sin ubicar en FieldData','Ya no figura en FieldData'];
var CAMP_GRUPOS=9, CAMP_HDR=10, CAMP_INI=11;     // fila de grupos, encabezados y 1er rodeo
var CAMP_TOROS=['Toros'];                       // 17/11/2026: solo Toros, no Toritos
var CAMP_TERNEROS=['Terneros','Terneras','Terneros/as'];
var CAMP_METODOS=['Natural','IATF + repaso','IATF sin repaso','A definir'];
var CAMP_RESERVA='TOROS EN RESERVA';
var CAMP_MARCA='Dato de FieldData';

// o: MAN = lo cargás vos · AUTO = FieldData, se recalcula siempre
//    EVENTO = FieldData, se llena una vez y respeta lo que corrijas · CALC = cuenta
var CAMP_COLS=[
 {k:'RODEO',      h:'RODEO',             w:60,  o:'MAN',    g:'',         f:'@',
  d:'Letra del rodeo. Es la clave de la fila: no se repite y no cambia en toda la campaña.'},
 {k:'POTRERO',    h:'POTRERO',           w:190, o:'MAN',    g:'',         f:'@',
  d:'Dónde está el rodeo hoy. Elegilo de la lista (son los potreros de FieldData). Si el rodeo se muda, lo cambiás acá: lo ya registrado (largada, juntada, tacto) queda.'},
 {k:'TOROS_FD',   h:'TOROS FIELDDATA',   w:85,  o:'AUTO',   g:'TOROS',    f:'#,##0',
  d:'Toros (sin toritos) que FieldData ubica hoy en el potrero.'},
 {k:'TOROS_CAMPO',h:'TOROS CAMPO',       w:85,  o:'MAN',    g:'TOROS',    f:'#,##0',
  d:'Conteo físico. Si no coincide con FieldData salta alerta: falta cargar un movimiento o faltan toros. Si lo dejás vacío se usa el dato de FieldData.'},
 {k:'VIENTRES',   h:'VIENTRES',          w:80,  o:'EVENTO', g:'SERVICIO', f:'#,##0',
  d:'Vacas Preñadas + Vacías + Con cría + Vaquillas 1 y 2 del potrero. Se actualiza sola hasta que hay fecha de LARGADA; desde ahí queda fija: son las entoradas y el denominador del % destete.'},
 {k:'TERNEROS',   h:'TERNEROS AL PIE',   w:85,  o:'AUTO',   g:'SERVICIO', f:'#,##0',
  d:'Terneros, terneras y terneros/as que FieldData ubica en el potrero. Si hay, el rodeo todavía no se destetó.'},
 {k:'METODO',     h:'MÉTODO',            w:115, o:'MAN',    g:'SERVICIO', f:'@',
  d:'Natural · IATF + repaso · IATF sin repaso · A definir. Reemplaza a los colores de la planilla anterior.'},
 {k:'F_IATF',     h:'FECHA IATF',        w:90,  o:'MAN',    g:'SERVICIO', f:'dd/mm/yyyy',
  d:'Fecha de inseminación. Mientras no pasó, no se alerta por toros faltantes: el repaso entra después.'},
 {k:'PCT_TOROS',  h:'% TOROS',           w:65,  o:'MAN',    g:'SERVICIO', f:'0%',
  d:'Toros por cada 100 vientres. Si lo dejás vacío se usa PCT_TOROS de CONFIG (4%).'},
 {k:'NECESARIOS', h:'TOROS NECESARIOS',  w:85,  o:'CALC',   g:'SERVICIO', f:'#,##0',
  d:'Vientres × % toros, redondeado hacia arriba. Con IATF sin repaso es 0.'},
 {k:'FALTAN',     h:'FALTAN TOROS',      w:75,  o:'CALC',   g:'SERVICIO', f:'+#,##0;-#,##0;0',
  d:'Necesarios menos los que hay (conteo de campo; si está vacío, FieldData). Negativo = sobran.'},
 {k:'LARGADA',    h:'LARGADA',           w:85,  o:'EVENTO', g:'CICLO',    f:'dd/mm/yyyy',
  d:'Primera entrada de toros al potrero en Cambios de Potreros, desde 30 días antes del inicio del servicio. Podés cargarla a mano.'},
 {k:'JUNTADA',    h:'JUNTADA',           w:85,  o:'EVENTO', g:'CICLO',    f:'dd/mm/yyyy',
  d:'Última salida de toros del potrero después de la largada, cuando en FieldData ya no queda ninguno.'},
 {k:'F_TACTO',    h:'FECHA TACTO',       w:85,  o:'EVENTO', g:'CICLO',    f:'dd/mm/yyyy',
  d:'Último tacto de FieldData en el potrero, desde 25 días después de la largada o la IATF. Los registros de una misma manga (10 días) se suman.'},
 {k:'PCT_PREÑEZ', h:'% PREÑEZ',          w:70,  o:'CALC',   g:'CICLO',    f:'0.0%',
  d:'Preñadas ÷ tactadas de ese tacto (columnas ocultas TACTADAS y PREÑADAS).'},
 {k:'F_DESTETE',  h:'FECHA DESTETE',     w:85,  o:'EVENTO', g:'CICLO',    f:'dd/mm/yyyy',
  d:'Última salida de terneros del potrero hacia un potrero de destete (POTREROS_DESTETE de CONFIG).'},
 {k:'PCT_DESTETE',h:'% DESTETE',         w:70,  o:'CALC',   g:'CICLO',    f:'0.0%',
  d:'Destetados ÷ vientres entorados (incluye los de rodeos fusionados en este).'},
 {k:'NOTA',       h:'ÚLT. NOTA DE CAMPO',w:300, o:'AUTO',   g:'GESTIÓN',  f:'@',
  d:'Última observación cargada en FieldData para el potrero (tacto, tratamiento, movimiento o cambio de lote), con fecha y origen.'},
 {k:'PROX',       h:'PRÓXIMA ACCIÓN',    w:170, o:'MAN',    g:'GESTIÓN',  f:'@',  d:'Lo que sigue con este rodeo.'},
 {k:'ALERTA',     h:'ALERTA',            w:290, o:'AUTO',   g:'GESTIÓN',  f:'@',
  d:'La más grave. Si hay más, dice (+N) y el detalle está en la nota de la celda.'},
 {k:'FUSION',     h:'FUSIONADO EN',      w:80,  o:'MAN',    g:'GESTIÓN',  f:'@',
  d:'Si este rodeo se juntó con otro, la letra del que queda. La fila se congela.'},
 {k:'TACTADAS',   h:'TACTADAS',          w:70,  o:'EVENTO', g:'DETALLE',  f:'#,##0',  d:'Detalle del tacto.'},
 {k:'PREÑADAS',   h:'PREÑADAS',          w:70,  o:'EVENTO', g:'DETALLE',  f:'#,##0',  d:'Detalle del tacto.'},
 {k:'DESTETADOS', h:'DESTETADOS',        w:75,  o:'EVENTO', g:'DETALLE',  f:'#,##0',  d:'Detalle del destete.'}
];
var CK={};
(function(){ for(var i=0;i<CAMP_COLS.length;i++) CK[CAMP_COLS[i].k]=i+1; })();

// Planilla SEGUIMIENTO_SERVICIO_26-27 de Pedro (13/11/2026), con los nombres de
// potrero llevados a FieldData. '10 A Ciguena' queda como estaba: es ambiguo
// (FieldData tiene "10 A Cañada Las Aves" y "10 B Cigüeña"). 3 AJENO no va.
// Columnas: letra, potrero, toros campo, método, fecha IATF, % toros, largada, próxima acción
var CAMP_SEMILLA={
  '26-27':{
    rodeos:[
      ['A','17 Las Aves',               11,'Natural',      '',          0.04,'2026-11-10','Destete'],
      ['B','Martineta Sur',              7,'Natural',      '',          0.04,'',          ''],
      ['C','5 Cigüeña',                  2,'Natural',      '',          0.04,'',          ''],
      ['D','3 Norte',                    3,'Natural',      '',          0.04,'2026-11-10',''],
      ['E','9 Tero Este',                2,'Natural',      '',          0.04,'',          ''],
      ['F','10 A Ciguena',               6,'IATF + repaso','2026-10-23',0.03,'2026-11-10',''],
      ['G','2 Cigüeña',                  0,'IATF + repaso','2026-12-15',0.04,'',          ''],
      ['H','3 Loro',                     0,'A definir',    '',          0.04,'',          'Analizar qué % inseminar'],
      ['I','8 Las Aves',                 0,'IATF + repaso','2026-11-27',0.04,'',          ''],
      ['J','10 C Del Medio Las Aves',    0,'A definir',    '',          0,   '',          'Analizar qué % inseminar'],
      ['K','10 D Cuervo Norte Las Aves', 0,'IATF + repaso','2027-01-01',0,   '',          ''],
      ['L','3 loro Depósito Grande',     0,'A definir',    '',          0.04,'',          'Tacto'],
      ['M','Montaras Centro',            0,'IATF + repaso','2026-12-15',0.04,'',          ''],
      ['N','14 A Las Aves',              0,'Natural',      '',          0.04,'',          'Matreras'],
      ['Ñ','13 Cigüeña',                24,'Natural',      '',          0.04,'',          '']
    ],
    reserva:{'7 Pato':5,'16 Fondo':10,'9 Tero Oeste':13,'12 Cigüeña':6,'16 Chico':6,
             '15 Las Aves':80,'Ensenada Las Aves':3}
  }
};

// ============================================================== ENTRADA ====

function campanaMenu_(ui){
  return ui.createMenu('🐄 Campaña')
    .addItem('🔄 Actualizar las 3 hojas','campanaActualizar')
    .addItem('🧹 Dejar visibles solo las 3 hojas','campanaSimplificar')
    .addItem('❓ Cómo funciona','campanaAyuda');
}

/** Lo llama finalizarImportacion() (en lugar de reconstruir) y el menú. */
function campanaActualizar(){
  var t0=Date.now();
  var ss=SpreadsheetApp.getActiveSpreadsheet();
  var fd=campFD_();
  var hojas=campHojas_(ss);
  var res=[], rodeos={};
  for(var i=0;i<hojas.length;i++){        // de la campaña más vieja a la más nueva
    var r=campActualizarHoja_(hojas[i],fd);
    res.push(r);
    for(var k in r.potreros) rodeos[k]=r.potreros[k];
  }
  var vac=campVacas_(ss,fd,rodeos);
  campResumen_(ss,fd,res,vac);
  Logger.log('Campaña actualizada en '+Math.round((Date.now()-t0)/1000)+' s');
  return res;
}

// ========================================================= FIELDDATA ====

function campFD_(){
  var exist=leer_('FD_EXISTENCIAS'), pot={}, nombres=[];
  for(var i=0;i<exist.length;i++){
    var p=exist[i]['Potrero'], t=exist[i]['Tipo de Animal'], cab=num_(exist[i]['Hoy']);
    if(p===''||p===null||p===undefined) continue;
    var k=norm_(p);
    if(!pot[k]){
      pot[k]={nombre:String(p),toros:0,vientres:0,terneros:0};
      if(k!=='potrero de inconsistencias') nombres.push(String(p));
    }
    if(enLista_(t,CAMP_TOROS)) pot[k].toros+=cab;
    if(enLista_(t,VIENTRES)) pot[k].vientres+=cab;
    if(enLista_(t,CAMP_TERNEROS)) pot[k].terneros+=cab;
  }
  nombres.sort(campOrden_);

  var cambios=[], cam=leer_('FD_CAMBIOS');
  for(var j=0;j<cam.length;j++){
    var f=cam[j]['Fecha'];
    if(!esFecha_(f)) continue;
    cambios.push({f:dia_(f), orig:norm_(cam[j]['Potrero Origen']), origN:String(cam[j]['Potrero Origen']||''),
      dest:norm_(cam[j]['Potrero Destino']), destN:String(cam[j]['Potrero Destino']||''),
      q:Math.abs(num_(cam[j]['Cantidad de Animales'])), tipo:cam[j]['Tipo de Animal']});
  }
  var tactos=[], tac=leer_('FD_TACTOS');
  for(var m=0;m<tac.length;m++){
    var ft=tac[m]['Fecha'];
    if(!esFecha_(ft)||!tac[m]['Potrero']) continue;
    tactos.push({f:dia_(ft), k:norm_(tac[m]['Potrero']), nombre:String(tac[m]['Potrero']),
      tac:num_(tac[m]['Animales tactados']), pre:num_(tac[m]['Animales preñados'])});
  }
  var pd=String(cfg_('POTREROS_DESTETE','Feedlot, Guachera, Ensenada')).split(','), dest=[];
  for(var d=0;d<pd.length;d++) if(norm_(pd[d])) dest.push(norm_(pd[d]));

  var notas={};
  try{ notas=indices_().notas||{}; }catch(e){}
  return {pot:pot, nombres:nombres, cambios:cambios, tactos:tactos, destete:dest,
          notas:notas, exist:exist, imp:cfg_('ÚLTIMA IMPORTACIÓN','')};
}

function campEsDestete_(fd,k){
  for(var i=0;i<fd.destete.length;i++) if(k.indexOf(fd.destete[i])>=0) return true;
  return false;
}

/** Primera entrada de toros al potrero, desde 30 días antes del servicio. */
function campLargada_(fd,k,srv){
  var desde=masDias_(srv.ini,-30), hasta=campMin_(srv.fin,hoy_()), best=null;
  for(var i=0;i<fd.cambios.length;i++){
    var c=fd.cambios[i];
    if(c.dest!==k||c.orig===k||!enLista_(c.tipo,CAMP_TOROS)) continue;
    if(c.f<desde||c.f>hasta) continue;
    if(!best||c.f<best.f) best=c;
  }
  if(!best) return null;
  var q=0, de=[];
  for(var j=0;j<fd.cambios.length;j++){
    var d=fd.cambios[j];
    if(d.dest===k&&d.orig!==k&&enLista_(d.tipo,CAMP_TOROS)&&d.f.getTime()===best.f.getTime()){
      q+=d.q; if(de.indexOf(d.origN)<0) de.push(d.origN);
    }
  }
  return {f:best.f, txt:'Cambios de Potreros '+fmt_(best.f)+': entran '+q+' Toros desde '+de.join(', ')+'.'};
}

/** Última salida de toros después de la largada. Solo si no queda ninguno. */
function campJuntada_(fd,k,srv,desde){
  var hasta=campMin_(masDias_(srv.fin,120),hoy_()), best=null;
  desde=desde||srv.ini;
  for(var i=0;i<fd.cambios.length;i++){
    var c=fd.cambios[i];
    if(c.orig!==k||c.dest===k||!enLista_(c.tipo,CAMP_TOROS)) continue;
    if(c.f<desde||c.f>hasta) continue;
    if(!best||c.f>best.f) best=c;
  }
  if(!best) return null;
  var q=0, a=[];
  for(var j=0;j<fd.cambios.length;j++){
    var d=fd.cambios[j];
    if(d.orig===k&&d.dest!==k&&enLista_(d.tipo,CAMP_TOROS)&&d.f.getTime()===best.f.getTime()){
      q+=d.q; if(a.indexOf(d.destN)<0) a.push(d.destN);
    }
  }
  return {f:best.f, txt:'Cambios de Potreros '+fmt_(best.f)+': salen '+q+' Toros hacia '+a.join(', ')+
          '. FieldData ya no tiene toros en el potrero.'};
}

/** Tacto del rodeo: el último en el potrero, sumando los registros de la misma manga. */
function campTacto_(fd,k,ref,srv){
  var desde=masDias_(ref,25), hasta=campMin_(masDias_(srv.fin,210),hoy_()), regs=[], ult=null;
  for(var i=0;i<fd.tactos.length;i++){
    var t=fd.tactos[i];
    if(t.k!==k||t.f<desde||t.f>hasta) continue;
    regs.push(t);
    if(!ult||t.f>ult) ult=t.f;
  }
  if(!regs.length) return null;
  var corte=masDias_(ult,-10), tac=0, pre=0, n=0, pri=ult;
  for(var j=0;j<regs.length;j++){
    if(regs[j].f<corte) continue;
    tac+=regs[j].tac; pre+=regs[j].pre; n++;
    if(regs[j].f<pri) pri=regs[j].f;
  }
  return {f:ult, tac:tac, pre:pre,
    txt:'Tactos de '+regs[0].nombre+': '+n+' registro(s)'+(n>1?' del '+fmt_(pri)+' al '+fmt_(ult):' del '+fmt_(ult))+
        ' · '+pre+' preñadas de '+tac+' tactadas.'};
}

/** Destete: terneros que salen del potrero hacia un potrero de destete. */
function campDestete_(fd,k,srv){
  var gest=num_(cfg_('DIAS_GESTACION',283))||283;
  var desde=masDias_(srv.ini,gest+30), hasta=campMin_(masDias_(srv.fin,gest+300),hoy_()), q=0, ult=null, a=[];
  for(var i=0;i<fd.cambios.length;i++){
    var c=fd.cambios[i];
    if(c.orig!==k||norm_(c.tipo).indexOf('tern')<0) continue;
    if(!campEsDestete_(fd,c.dest)||campEsDestete_(fd,c.orig)) continue;
    if(c.f<desde||c.f>hasta) continue;
    q+=c.q; if(!ult||c.f>ult) ult=c.f;
    if(a.indexOf(c.destN)<0) a.push(c.destN);
  }
  if(!ult) return null;
  return {f:ult, q:q, txt:'Cambios de Potreros: '+q+' terneros hacia '+a.join(', ')+', último el '+fmt_(ult)+'.'};
}

// ============================================================== HOJAS ====

function campEtiqueta_(srv){ return campana_(srv).substring(2); }    // 2026-27 → 26-27

function campHojas_(ss){
  var srv=servicio_();
  var nombre=CAMP_PREFIJO+campEtiqueta_(srv);
  if(!ss.getSheetByName(nombre)) campCrear_(ss,nombre,srv);
  var out=[], hs=ss.getSheets();
  for(var i=0;i<hs.length;i++)
    if(/^SERVICIO \d{2}(-\d{2})?$/.test(hs[i].getName())) out.push(hs[i]);
  return out;
}

/** Hoja nueva: con la semilla si es 26-27; si no, copia letras y potreros de la anterior. */
function campCrear_(ss,nombre,srv){
  var sh=ss.insertSheet(nombre), nC=CAMP_COLS.length;
  sh.getRange(2,1,1,4).setValues([['Inicio servicio',srv.ini,'Fin servicio',srv.fin]]);
  var et=nombre.substring(CAMP_PREFIJO.length), sem=CAMP_SEMILLA[et], filas=[], reserva={};
  var vacia=function(){ var f=[]; for(var c=0;c<nC;c++) f.push(''); return f; };
  if(sem){
    for(var i=0;i<sem.rodeos.length;i++){
      var r=sem.rodeos[i], f=vacia();
      f[CK.RODEO-1]=r[0]; f[CK.POTRERO-1]=r[1]; f[CK.TOROS_CAMPO-1]=r[2];
      f[CK.METODO-1]=r[3]; f[CK.F_IATF-1]=campFecha_(r[4]); f[CK.PCT_TOROS-1]=r[5];
      f[CK.LARGADA-1]=campFecha_(r[6]); f[CK.PROX-1]=r[7];
      filas.push(f);
    }
    reserva=sem.reserva;
  } else {
    var prev=campAnterior_(ss,nombre);
    if(prev){
      var n=campContar_(prev);
      if(n){
        var v=prev.getRange(CAMP_INI,1,n,nC).getValues();
        for(var j=0;j<n;j++){
          if(campTxt_(v[j][CK.FUSION-1])||!campTxt_(v[j][CK.RODEO-1])) continue;
          var g=vacia();
          g[CK.RODEO-1]=v[j][CK.RODEO-1]; g[CK.POTRERO-1]=v[j][CK.POTRERO-1];
          g[CK.PCT_TOROS-1]=v[j][CK.PCT_TOROS-1];
          filas.push(g);
        }
      }
    }
  }
  if(filas.length) sh.getRange(CAMP_INI,1,filas.length,nC).setValues(filas);
  var rr=CAMP_INI+filas.length+2, ks=Object.keys(reserva);
  sh.getRange(rr,1).setValue(CAMP_RESERVA);
  if(ks.length){
    var rv=[];
    for(var x=0;x<ks.length;x++) rv.push([ks[x],'',reserva[ks[x]]]);
    sh.getRange(rr+2,2,rv.length,3).setValues(rv);
  }
  return sh;
}

function campAnterior_(ss,nombre){
  var hs=ss.getSheets(), mejor=null;
  for(var i=0;i<hs.length;i++){
    var n=hs[i].getName();
    if(n===nombre||!/^SERVICIO \d{2}(-\d{2})?$/.test(n)) continue;
    if(!mejor||n>mejor.getName()) mejor=hs[i];
  }
  return mejor;
}

/**
 * Filas de rodeo: desde CAMP_INI hasta la última fila con letra o potrero antes
 * del bloque de reserva. Una fila con la letra borrada en el medio NO corta la
 * tabla: se ignora y lo de abajo queda intacto.
 */
function campContar_(sh){
  var last=sh.getLastRow(), n=0;
  if(last<CAMP_INI) return 0;
  var a=sh.getRange(CAMP_INI,1,last-CAMP_INI+1,2).getValues();
  for(var i=0;i<a.length;i++){
    if(campTxt_(a[i][0])===CAMP_RESERVA) break;
    if(campTxt_(a[i][0])!==''||campTxt_(a[i][1])!=='') n=i+1;
  }
  return n;
}

function campVentana_(sh){
  var v=sh.getRange(2,1,1,4).getValues()[0];
  var def=servicio_();
  return {ini:esFecha_(v[1])?dia_(v[1]):def.ini, fin:esFecha_(v[3])?dia_(v[3]):def.fin};
}

// ====================================================== ACTUALIZAR UNA ====

function campActualizarHoja_(sh,fd){
  var srv=campVentana_(sh), hoy=hoy_(), nC=CAMP_COLS.length;
  var etapa=campEtapa_(srv,hoy);
  campEncabezado_(sh,srv,etapa,fd);

  var n=campContar_(sh);
  var resPrev=campLeerReserva_(sh,CAMP_INI+n);
  var V=[], N=[];
  if(n){ var rg=sh.getRange(CAMP_INI,1,n,nC); V=rg.getValues(); N=rg.getNotes(); }

  var pctDef=campPct_(cfg_('PCT_TOROS',0.04),0.04);
  var diasT=num_(cfg_('DIAS_TACTO_TRAS_JUNTADA',60))||60;

  // pre-pasada: letras repetidas, potreros compartidos, fusiones
  var porLetra={}, porPot={}, sumaFus={};
  for(var i=0;i<n;i++){
    var L=campTxt_(V[i][CK.RODEO-1]).toUpperCase(), fu=campTxt_(V[i][CK.FUSION-1]).toUpperCase();
    if(!L) continue;
    porLetra[L]=(porLetra[L]||0)+1;
    if(fu){ sumaFus[fu]=(sumaFus[fu]||0)+num_(V[i][CK.VIENTRES-1]); continue; }
    var kp=norm_(V[i][CK.POTRERO-1]);
    if(kp){ if(!porPot[kp]) porPot[kp]=[]; porPot[kp].push(L); }
  }

  var usados={}, sev=[], tot={nec:0,pues:0,fal:0,vie:0,tac:0,pre:0,des:0,alertas:0};
  for(var r=0;r<n;r++){
    var row=V[r], nt=N[r];
    var g=function(k){return row[CK[k]-1];};
    var s=function(k,v){row[CK[k]-1]=v;};
    var letra=campTxt_(g('RODEO')).toUpperCase();
    var fus=campTxt_(g('FUSION')).toUpperCase();
    if(!letra){
      var conPot=campTxt_(g('POTRERO'))!=='';
      s('ALERTA',conPot?'Falta la letra del rodeo: la fila no se calcula':''); nt[CK.ALERTA-1]='';
      sev.push(conPot?'MEDIA':'');
      continue;
    }
    var sumar=function(){
      tot.vie+=num_(g('VIENTRES')); tot.tac+=num_(g('TACTADAS'));
      tot.pre+=num_(g('PREÑADAS')); tot.des+=num_(g('DESTETADOS'));
    };
    if(fus){
      sumar();
      s('ALERTA','Fusionado en '+fus+': fila congelada'); nt[CK.ALERTA-1]=''; sev.push('FUS');
      continue;
    }

    var potTxt=campTxt_(g('POTRERO')), k=norm_(potTxt), P=k?fd.pot[k]:null;
    if(P){ usados[k]=1; }

    // ---- siempre vivos
    s('TOROS_FD',P?P.toros:'');
    s('TERNEROS',P?P.terneros:'');
    s('NOTA',campNota_(fd.notas[k]));

    // ---- eventos
    if(P){
      var largada=g('LARGADA');
      if(campEditable_(g('VIENTRES'),nt[CK.VIENTRES-1])&&(!esFecha_(largada)||g('VIENTRES')===''))
        campAuto_(row,nt,'VIENTRES',P.vientres,'Existencias de '+P.nombre+' en FieldData '+
          (esFecha_(fd.imp)?'('+fmt_(fd.imp)+')':'')+
          (esFecha_(largada)?'. Quedó fija al haber largada.':'. Se actualiza hasta que haya fecha de largada.'));
      if(g('LARGADA')===''){
        var La=campLargada_(fd,k,srv);
        if(La) campAuto_(row,nt,'LARGADA',La.f,La.txt);
      }
      if(g('JUNTADA')===''&&P.toros===0){
        var Ju=campJuntada_(fd,k,srv,esFecha_(g('LARGADA'))?g('LARGADA'):null);
        if(Ju) campAuto_(row,nt,'JUNTADA',Ju.f,Ju.txt);
      }
      if(campEditable_(g('F_TACTO'),nt[CK.F_TACTO-1])){
        var Ta=campTacto_(fd,k,campRef_(row,srv),srv);
        if(Ta){
          campAuto_(row,nt,'F_TACTO',Ta.f,Ta.txt);
          campAuto_(row,nt,'TACTADAS',Ta.tac,Ta.txt);
          campAuto_(row,nt,'PREÑADAS',Ta.pre,Ta.txt);
        }
      }
      if(campEditable_(g('F_DESTETE'),nt[CK.F_DESTETE-1])){
        var De=campDestete_(fd,k,srv);
        if(De){ campAuto_(row,nt,'F_DESTETE',De.f,De.txt); campAuto_(row,nt,'DESTETADOS',De.q,De.txt); }
      }
    }

    if(P) usados[k]={letra:letra, tacto:esFecha_(g('F_TACTO'))};

    // ---- cuentas
    sumar();
    var met=campTxt_(g('METODO'));
    var pct=campPct_(g('PCT_TOROS'),pctDef);
    var vi=num_(g('VIENTRES'));
    var nec=(met==='IATF sin repaso')?0:Math.ceil(Math.round(vi*pct*1000)/1000);
    var campo=g('TOROS_CAMPO'), hayCampo=(campo!==''&&campo!==null);
    var pues=hayCampo?num_(campo):(P?P.toros:0);
    s('NECESARIOS',nec); s('FALTAN',nec-pues);
    var tac=num_(g('TACTADAS')), pre=num_(g('PREÑADAS'));
    if(tac>0) s('PCT_PREÑEZ',pre/tac);
    var ent=vi+(sumaFus[letra]||0), des=num_(g('DESTETADOS'));
    if(des>0&&ent>0) s('PCT_DESTETE',des/ent);
    tot.nec+=nec; tot.pues+=pues; tot.fal+=Math.max(0,nec-pues);

    // ---- alertas (de más grave a menos)
    var al=[];
    if(porLetra[letra]>1) al.push(['ALTA','La letra '+letra+' está repetida']);
    if(!potTxt) al.push(['ALTA','Falta el potrero']);
    else if(!P) al.push(['ALTA','"'+potTxt+'" no está en FieldData: elegí el potrero de la lista']);
    if(P){
      var enServ=hoy>=masDias_(srv.ini,-15)&&hoy<=srv.fin, post=hoy>srv.fin;
      if(post&&P.toros>0&&P.vientres>0&&met!=='IATF sin repaso')
        al.push(['ALTA','Servicio terminado el '+fmt_(srv.fin)+' y siguen '+P.toros+' toros con '+
                 P.vientres+' vientres: riesgo de partos fuera de ventana']);
      if(porPot[k]&&porPot[k].length>1)
        al.push(['MEDIA',P.nombre+' está en los rodeos '+porPot[k].join(' y ')+
                 ': si se juntaron, completá FUSIONADO EN']);
      if(met==='A definir'&&!post&&hoy>=masDias_(srv.ini,-30)) al.push(['MEDIA','Método a definir: IATF o natural']);
      if(met==='IATF + repaso'&&pct===0) al.push(['MEDIA','IATF + repaso con 0% de toros: definir los toros de repaso']);
      var fi=g('F_IATF'), espera=met.indexOf('IATF')===0&&esFecha_(fi)&&hoy<masDias_(fi,7);
      if(enServ&&nec-pues>0&&met!=='IATF sin repaso'&&!espera)
        al.push(['ALTA','Faltan '+(nec-pues)+' toros']);
      if(hayCampo&&num_(campo)!==P.toros&&!esFecha_(g('JUNTADA')))
        al.push(['MEDIA','FieldData tiene '+P.toros+' toros y el conteo de campo '+num_(campo)+
                 ': falta cargar un movimiento o faltan toros']);
      if(esFecha_(g('LARGADA'))&&vi>0&&P.vientres<vi*0.5&&g('F_TACTO')==='')
        al.push(['MEDIA','Quedan '+P.vientres+' de '+vi+' vientres en '+P.nombre+
                 ': si el rodeo se mudó, cambiá el POTRERO']);
      if(enServ&&P.toros>0&&!esFecha_(g('LARGADA')))
        al.push(['BAJA','Hay '+P.toros+' toros en el potrero y no hay fecha de largada']);
      var jun=g('JUNTADA');
      if(esFecha_(jun)&&g('F_TACTO')===''&&difDias_(hoy,jun)>diasT)
        al.push(['MEDIA','Juntada hace '+difDias_(hoy,jun)+' días y sin tacto']);
      if(P.vientres===0&&vi===0) al.push(['BAJA','Sin vientres en el potrero']);
    }
    var ord={ALTA:0,MEDIA:1,BAJA:2};
    al.sort(function(a,b){return ord[a[0]]-ord[b[0]];});
    s('ALERTA',al.length?al[0][1]+(al.length>1?'  (+'+(al.length-1)+')':''):'');
    var lineas=[]; for(var z=0;z<al.length;z++) lineas.push(al[z][0]+' · '+al[z][1]);
    nt[CK.ALERTA-1]=al.length>1?lineas.join('\n'):'';
    sev.push(al.length?al[0][0]:'');
    if(al.length&&al[0][0]!=='BAJA') tot.alertas++;
  }

  // ---- escribir solo columnas que no son tuyas
  if(n){
    for(var c=0;c<nC;c++){
      if(CAMP_COLS[c].o==='MAN') continue;
      var col=[], ncol=[];
      for(var q=0;q<n;q++){ col.push([V[q][c]]); ncol.push([N[q][c]]); }
      sh.getRange(CAMP_INI,c+1,n,1).setValues(col).setNotes(ncol);
    }
  }
  // ---- reserva de toros (debajo de los rodeos; lo escribe entero el script)
  var res=campReserva_(sh,n,fd,usados,resPrev);
  campFormatoFilas_(sh,n,sev,fd);

  // ---- balance y campaña (filas 4-6)
  campBalance_(sh,tot,res);
  return {nombre:sh.getName(), etapa:etapa, vientres:tot.vie,
          pctPre:tot.tac>0?tot.pre/tot.tac:'', pctDes:(tot.vie>0&&tot.des>0)?tot.des/tot.vie:'',
          faltan:tot.fal, alertas:tot.alertas, rodeos:n, potreros:usados};
}

// ====================================================== ESCRITURA ====

function campEncabezado_(sh,srv,etapa,fd){
  var nC=CAMP_COLS.length;
  sh.getRange('A1').setValue(sh.getName()).setFontSize(16).setFontWeight('bold').setFontColor(HEAD);
  sh.getRange('C1').setValue('Etapa: '+etapa).setFontWeight('bold').setFontColor(CALC);
  sh.getRange('A2').setValue('Inicio servicio'); sh.getRange('C2').setValue('Fin servicio');
  sh.getRange('B2').setNumberFormat('dd/mm/yyyy').setBackground(AMARILLO);
  sh.getRange('D2').setNumberFormat('dd/mm/yyyy').setBackground(AMARILLO);
  sh.getRange('F2').setValue('FieldData importado: '+(esFecha_(fd.imp)?fmt_(fd.imp):'—'))
    .setFontSize(9).setFontColor('#888');

  var grupos=[], hs=[];
  for(var i=0;i<nC;i++){
    var gr=CAMP_COLS[i].g, ant=i>0?CAMP_COLS[i-1].g:null;
    grupos.push(gr&&gr!==ant?gr:'');
    hs.push(CAMP_COLS[i].h);
  }
  sh.getRange(CAMP_GRUPOS,1,1,nC).setValues([grupos]).setFontWeight('bold').setFontColor(HEAD)
    .setBackground(BLOQUE);
  var hr=sh.getRange(CAMP_HDR,1,1,nC);
  hr.setValues([hs]).setFontWeight('bold').setFontColor('#FFF').setWrap(true)
    .setVerticalAlignment('middle');
  var notas=[];
  for(var j=0;j<nC;j++){
    var o=CAMP_COLS[j].o;
    sh.getRange(CAMP_HDR,j+1).setBackground(o==='MAN'?HEAD:(o==='CALC'?CALC:IMPORT));
    sh.setColumnWidth(j+1,CAMP_COLS[j].w);
    notas.push((o==='MAN'?'A MANO. ':o==='CALC'?'CUENTA. ':'FIELDDATA. ')+CAMP_COLS[j].d);
  }
  hr.setNotes([notas]);
  sh.setRowHeight(CAMP_HDR,40);
  sh.setFrozenRows(CAMP_HDR); sh.setFrozenColumns(2);
  try{ sh.hideColumns(CK.TACTADAS,3); }catch(e){}
}

function campFormatoFilas_(sh,n,sev,fd){
  var nC=CAMP_COLS.length;
  if(!n) return;
  for(var c=0;c<nC;c++){
    var d=CAMP_COLS[c], rg=sh.getRange(CAMP_INI,c+1,n,1);
    rg.setNumberFormat(d.f).setBackground(d.o==='MAN'?AMARILLO:null).setFontColor('#000');
    if(d.k==='NOTA'||d.k==='ALERTA') rg.setWrap(true).setFontSize(9);
  }
  // listas desplegables (una fila extra para sumar un rodeo)
  sh.getRange(CAMP_INI,CK.POTRERO,n+1,1).setDataValidation(SpreadsheetApp.newDataValidation()
    .requireValueInList(fd.nombres,true).setAllowInvalid(true).build());
  sh.getRange(CAMP_INI,CK.METODO,n+1,1).setDataValidation(SpreadsheetApp.newDataValidation()
    .requireValueInList(CAMP_METODOS,true).setAllowInvalid(true).build());
  for(var r=0;r<n;r++){
    if(sev[r]==='FUS'){
      sh.getRange(CAMP_INI+r,1,1,nC).setBackground(GRIS).setFontColor('#999');
    } else if(sev[r]==='ALTA'){
      sh.getRange(CAMP_INI+r,CK.ALERTA).setBackground(ROJO);
    } else if(sev[r]==='MEDIA'){
      sh.getRange(CAMP_INI+r,CK.ALERTA).setBackground(AMBAR);
    }
  }
}

function campLeerReserva_(sh,desde){
  var out={}, last=sh.getLastRow();
  if(last<desde) return out;
  var v=sh.getRange(desde,1,last-desde+1,4).getValues(), m=-1;
  for(var i=0;i<v.length;i++) if(campTxt_(v[i][0])===CAMP_RESERVA){ m=i; break; }
  if(m<0) return out;
  for(var j=m+2;j<v.length;j++){
    var p=campTxt_(v[j][1]);
    if(!p||p==='TOTAL RESERVA') break;
    var c=v[j][3];
    out[norm_(p)]={nombre:p, campo:(c===''||c===null)?'':num_(c)};
  }
  return out;
}

function campReserva_(sh,n,fd,usados,prev){
  var nC=CAMP_COLS.length, desde=CAMP_INI+n, last=sh.getLastRow();
  if(last>=desde){
    var lim=sh.getRange(desde,1,last-desde+1,nC);
    lim.clear(); lim.clearNote(); lim.clearDataValidations();
  }
  var filas={};
  for(var k in fd.pot) if(fd.pot[k].toros>0&&!usados[k]) filas[k]={nombre:fd.pot[k].nombre,fd:fd.pot[k].toros,campo:''};
  for(var p in prev){
    if(usados[p]) continue;
    if(!filas[p]){
      if(prev[p].campo==='') continue;
      filas[p]={nombre:fd.pot[p]?fd.pot[p].nombre:prev[p].nombre, fd:fd.pot[p]?fd.pot[p].toros:0, campo:''};
    }
    filas[p].campo=prev[p].campo;
  }
  var ks=Object.keys(filas).sort(function(a,b){return campOrden_(filas[a].nombre,filas[b].nombre);});
  var rr=desde+2;
  sh.getRange(rr,1).setValue(CAMP_RESERVA).setFontWeight('bold').setFontColor(HEAD);
  sh.getRange(rr,2).setValue('Potreros con toros que no son de ningún rodeo. TOROS CAMPO es tuyo.')
    .setFontSize(9).setFontColor('#888');
  var hd=sh.getRange(rr+1,2,1,4);
  hd.setValues([['POTRERO','TOROS FIELDDATA','TOROS CAMPO','DIFERENCIA']])
    .setFontWeight('bold').setFontColor('#FFF').setBackground(IMPORT);
  sh.getRange(rr+1,4).setBackground(HEAD);
  sh.getRange(rr+1,CK.NOTA).setValue('ÚLT. NOTA DE CAMPO').setFontWeight('bold')
    .setFontColor('#FFF').setBackground(IMPORT);
  var totFD=0, totC=0, hayC=false, out=[], notas=[];
  for(var i=0;i<ks.length;i++){
    var f=filas[ks[i]], dif=f.campo===''?'':f.fd-f.campo;
    totFD+=f.fd; if(f.campo!==''){ totC+=f.campo; hayC=true; }
    out.push([f.nombre,f.fd,f.campo,dif]); notas.push([campNota_(fd.notas[ks[i]])]);
  }
  if(out.length){
    sh.getRange(rr+2,2,out.length,4).setValues(out).setNumberFormat('#,##0');
    sh.getRange(rr+2,5,out.length,1).setNumberFormat('+#,##0;-#,##0;0');
    sh.getRange(rr+2,4,out.length,1).setBackground(AMARILLO);
    sh.getRange(rr+2,CK.NOTA,out.length,1).setValues(notas).setWrap(true).setFontSize(9);
  }
  var rt=rr+2+out.length;
  sh.getRange(rt,2,1,3).setValues([['TOTAL RESERVA',totFD,hayC?totC:'']]).setFontWeight('bold');
  sh.getRange(rt,2,1,4).setBackground(VERDE);
  return {fd:totFD, campo:totC, hayCampo:hayC};
}

function campBalance_(sh,t,res){
  var disp=res.hayCampo?res.campo:res.fd, txt, color;
  if(t.fal===0){ txt='Todos los rodeos cubiertos'; color=VERDE; }
  else if(disp>=t.fal){ txt='Alcanzan: faltan '+t.fal+' y hay '+disp+' en reserva ('+
                        (res.hayCampo?'conteo de campo':'FieldData')+')'; color=VERDE; }
  else { txt='No alcanzan: faltan '+(t.fal-disp)+' toros'; color=ROJO; }
  sh.getRange('B4').setValue('BALANCE DE TOROS').setFontWeight('bold').setFontColor(HEAD);
  sh.getRange(5,2,1,6).setValues([['Necesarios','Puestos en rodeos','Faltan','Reserva FieldData',
    'Reserva campo','Resultado']]).setFontWeight('bold').setFontColor('#FFF').setBackground(HEAD).setWrap(true);
  sh.getRange(6,2,1,6).setValues([[t.nec,t.pues,t.fal,res.fd,res.hayCampo?res.campo:'',txt]]);
  sh.getRange(6,2,1,5).setNumberFormat('#,##0');
  sh.getRange(6,7).setBackground(color).setWrap(true).setFontWeight('bold');

  var l0=CK.LARGADA;
  sh.getRange(4,l0).setValue('CAMPAÑA').setFontWeight('bold').setFontColor(HEAD);
  sh.getRange(5,l0,1,6).setValues([['Vientres','Tactadas','Preñadas','% preñez','Destetados','% destete']])
    .setFontWeight('bold').setFontColor('#FFF').setBackground(HEAD);
  sh.getRange(6,l0,1,6).setValues([[t.vie,t.tac||'',t.pre||'',t.tac>0?t.pre/t.tac:'',t.des||'',
    (t.vie>0&&t.des>0)?t.des/t.vie:'']]);
  sh.getRange(6,l0,1,3).setNumberFormat('#,##0'); sh.getRange(6,l0+4).setNumberFormat('#,##0');
  sh.getRange(6,l0+3).setNumberFormat('0.0%'); sh.getRange(6,l0+5).setNumberFormat('0.0%');
}

// ========================================================= RESUMEN ====

function campResumen_(ss,fd,res,vac){
  var sh=ss.getSheetByName(CAMP_RESUMEN)||ss.insertSheet(CAMP_RESUMEN);
  sh.clear(); sh.clearNotes(); sh.setHiddenGridlines(true);
  sh.setColumnWidth(1,28); sh.setColumnWidth(2,250);
  sh.setColumnWidths(3,5,100); sh.setColumnWidth(8,300);

  sh.getRange('B2').setValue('LTSA · Rodeos').setFontSize(17).setFontWeight('bold').setFontColor(HEAD);
  sh.getRange('B3').setValue('FieldData importado: '+(esFecha_(fd.imp)?fmt_(fd.imp):'—')+
    (esFecha_(fd.imp)&&difDias_(hoy_(),fd.imp)>9?'   ·   ⚠ DATO VIEJO: hace '+difDias_(hoy_(),fd.imp)+
     ' días que no entra nada de FieldData':''))
    .setFontSize(9).setFontColor(esFecha_(fd.imp)&&difDias_(hoy_(),fd.imp)>9?'#C00000':'#888');

  // --- Limpieza de vacas (el objetivo de la campaña)
  var r=5;
  sh.getRange(r,2).setValue('LIMPIEZA DE VACAS NO PRODUCTIVAS').setFontWeight('bold').setFontColor(HEAD); r++;
  sh.getRange(r,2,1,6).setValues([['No productivas hoy','Kg estimados','Valor estimado',
    'Vendidas desde '+(esFecha_(vac.desde)?fmt_(vac.desde):'—'),'Kg vendidos','Avance vs meta']])
    .setFontWeight('bold').setBackground(HEAD).setFontColor('#FFF').setWrap(true);
  r++;
  sh.getRange(r,2,1,6).setValues([[vac.cab,vac.kg,vac.valor,vac.vendidas,vac.kgVend,vac.avance]]);
  sh.getRange(r,2,1,2).setNumberFormat('#,##0'); sh.getRange(r,4).setNumberFormat('$ #,##0');
  sh.getRange(r,5,1,2).setNumberFormat('#,##0'); sh.getRange(r,7).setNumberFormat('0%');
  sh.getRange(r,2).setFontWeight('bold').setFontSize(13);
  r++;
  sh.getRange(r,2).setValue(vac.precio?'Valor al precio cargado en VACAS A VENDER ($ '+
    Math.round(vac.precio).toLocaleString('es-AR')+'/kg'+(esFecha_(vac.fechaPrecio)?' del '+fmt_(vac.fechaPrecio):'')+
    '). El detalle por potrero está en VACAS A VENDER.':
    'Cargá el precio de la vaca en VACAS A VENDER (celda B3) para ver el valor.')
    .setFontSize(9).setFontColor('#888');
  if(vac.enServicio){
    r++;
    sh.getRange(r,2).setValue('Además hay '+vac.enServicio+' vacías dentro de rodeos en servicio: '+
      'se definen en el tacto.').setFontSize(9).setFontColor('#888');
  }

  // --- Campañas
  r+=3;
  sh.getRange(r,2).setValue('CAMPAÑAS').setFontWeight('bold').setFontColor(HEAD); r++;
  sh.getRange(r,2,1,7).setValues([['Campaña','Vientres','% preñez','% destete','Toros que faltan',
    'Rodeos con alerta','Etapa']]).setFontWeight('bold').setBackground(HEAD).setFontColor('#FFF');
  r++;
  for(var i=0;i<res.length;i++){
    var x=res[i];
    sh.getRange(r,2,1,7).setValues([[x.nombre,x.vientres,x.pctPre,x.pctDes,x.faltan,
      x.alertas+' de '+x.rodeos,x.etapa]]);
    sh.getRange(r,3).setNumberFormat('#,##0'); sh.getRange(r,4,1,2).setNumberFormat('0.0%');
    sh.getRange(r,6).setNumberFormat('#,##0');
    if(x.faltan>0) sh.getRange(r,6).setBackground(AMBAR);
    r++;
  }
  sh.getRange(r,2).setValue('El detalle de cada rodeo está en su hoja SERVICIO.')
    .setFontSize(9).setFontColor('#888');

  // --- Movimiento del mes (la misma tabla de Rodeos)
  r+=3;
  r=tablaMensual_(sh,r);

  // --- Existencias por bloque
  r+=2;
  sh.getRange(r,2).setValue('EXISTENCIAS POR BLOQUE').setFontWeight('bold').setFontColor(HEAD);
  sh.getRange(r,2).setNote('Lotes = combinaciones potrero + categoría con hacienda. '+
    'No son los rodeos (letras) de la hoja SERVICIO.');
  r++;
  sh.getRange(r,2,1,5).setValues([['Bloque','Cabezas','Hectáreas','Cab/ha','Lotes']])
    .setFontWeight('bold').setBackground(HEAD).setFontColor('#FFF');
  r++;
  var bl=campBloques_(fd.exist), totCab=0;
  for(var b=0;b<bl.length;b++){
    var t=bl[b]; totCab+=t.cab;
    sh.getRange(r,2,1,5).setValues([[t.nombre,t.cab,t.ha||'',t.ha>0?t.cab/t.ha:'',t.n]]);
    sh.getRange(r,2).setFontWeight('bold');
    sh.getRange(r,3,1,2).setNumberFormat('#,##0'); sh.getRange(r,5).setNumberFormat('0.00');
    if(b%2===1) sh.getRange(r,2,1,5).setBackground(GRIS);
    r++;
  }
  sh.getRange(r,2,1,2).setValues([['TOTAL',totCab]]).setFontWeight('bold');
  sh.getRange(r,3).setNumberFormat('#,##0');
  sh.getRange(r,2,1,5).setBackground(VERDE);
}

/** Misma cuenta que el bloque EXISTENCIAS POR BLOQUE del RESUMEN de Rodeos v8. */
function campBloques_(exist){
  var exc=excepciones_(), acc={}, ha={};
  for(var i=0;i<exist.length;i++){
    var pot=exist[i]['Potrero'], h=parseFloat(exist[i]['Hectáreas']);
    if(pot&&!isNaN(h)) ha[norm_(pot)]=h;
  }
  for(var j=0;j<exist.length;j++){
    var p=exist[j]['Potrero'], tipo=exist[j]['Tipo de Animal'], cab=num_(exist[j]['Hoy']);
    if(!p||cab===0) continue;
    var b=bloqueDe_(p,tipo,exc), k=norm_(p);
    if(!acc[b]) acc[b]={nombre:b,cab:0,ha:0,n:0,vistos:{}};
    acc[b].cab+=cab; acc[b].n++;
    if(!acc[b].vistos[k]&&ha[k]>0){ acc[b].ha+=ha[k]; acc[b].vistos[k]=1; }
  }
  var out=[];
  for(var x=0;x<BLOQUES.length;x++) if(acc[BLOQUES[x].nombre]) out.push(acc[BLOQUES[x].nombre]);
  return out;
}

// ================================================== VACAS A VENDER ====
//
// Vaca no productiva, por potrero y categoría, con este criterio:
//   · Vacas CUT y Vacas Rechazos: siempre (ya están marcadas para salir).
//   · Vacas Vacías fuera de un rodeo de servicio: no van a dar ternero.
//   · Vacas Vacías en un rodeo que ya tiene tacto: vacías confirmadas.
//   · Vacas Vacías en un rodeo en servicio sin tacto: NO entran (se están
//     sirviendo); se informan aparte.
//   · En el Feedlot: se listan como "en terminación".
//   · En "Potrero de inconsistencias": sin ubicar.
// Kg: último pesaje del potrero (180 días); si no hay, promedio de la
// categoría en 12 meses. Valor: kg × precio que cargás en B3.

function campVacas_(ss,fd,rodeos){
  var sh=ss.getSheetByName(CAMP_VACAS), nueva=!sh, nC=VAC_COLS.length;
  if(!sh) sh=ss.insertSheet(CAMP_VACAS);

  // entradas amarillas (B3 precio, D3 fecha, B4 meta, D4 desde): se leen y se respetan
  var ent=sh.getRange(3,1,2,4).getValues();
  var precio=num_(ent[0][1])||0, fPrecio=ent[0][3], meta=num_(ent[1][1])||0;
  var desde=esFecha_(ent[1][3])?dia_(ent[1][3]):servicio_().ini;

  // lo cargado a mano en la tabla, por potrero + categoría
  var man={}, last=sh.getLastRow();
  if(!nueva&&last>=VAC_INI){
    var v=sh.getRange(VAC_INI,1,last-VAC_INI+1,nC).getValues();
    for(var i=0;i<v.length;i++){
      var p=campTxt_(v[i][0]), c=campTxt_(v[i][1]);
      if(!p||!c) continue;
      var m=[v[i][8],v[i][9],v[i][10]];
      if(m.some(function(x){return x!==''&&x!==null;})) man[norm_(p)+'|'+norm_(c)]={p:p,c:c,m:m};
    }
  }

  var pesos=campPesos_(), filas=[], enServ=0;
  for(var e=0;e<fd.exist.length;e++){
    var pot=fd.exist[e]['Potrero'], cat=fd.exist[e]['Tipo de Animal'], cab=num_(fd.exist[e]['Hoy']);
    if(!pot||cab<=0||!enLista_(cat,VAC_CATS)) continue;
    var k=norm_(pot), motivo;
    if(k==='potrero de inconsistencias') motivo='Sin ubicar en FieldData';
    else if(k.indexOf('feedlot')>=0) motivo='En feedlot (terminación)';
    else if(norm_(cat)==='vacas cut') motivo='Refugo · CUT';
    else if(norm_(cat)==='vacas rechazos') motivo='Rechazo';
    else {
      var ro=rodeos[k];
      if(ro&&!ro.tacto){ enServ+=cab; continue; }
      motivo=ro?'Vacía al tacto · rodeo '+ro.letra:'Vacía fuera de servicio';
    }
    var pe=campPeso_(pesos,k,cat), kg=pe.kg?cab*pe.kg:'';
    var clave=k+'|'+norm_(cat), mm=man[clave]; delete man[clave];
    filas.push({o:campOrdenMotivo_(motivo), nota:pe.txt, f:[String(pot),cat,motivo,cab,pe.kg||'',kg,
      (precio&&kg)?kg*precio:'',campNota_(fd.notas[k]),mm?mm.m[0]:'',mm?mm.m[1]:'',mm?mm.m[2]:'']});
  }
  // lo que tenía una decisión cargada y ya no está en FieldData queda a la vista
  for(var kk in man){
    filas.push({o:campOrdenMotivo_('Ya no figura en FieldData'), nota:'', f:[man[kk].p,man[kk].c,
      'Ya no figura en FieldData (¿vendida o movida?)',0,'','','','',man[kk].m[0],man[kk].m[1],man[kk].m[2]]});
  }
  filas.sort(function(a,b){ return (a.o-b.o)||(b.f[3]-a.f[3]); });

  var tot={cab:0,kg:0,valor:0};
  for(var t=0;t<filas.length;t++){
    tot.cab+=num_(filas[t].f[3]); tot.kg+=num_(filas[t].f[5]); tot.valor+=num_(filas[t].f[6]);
  }
  var vend=campVentas_(desde);

  // ---- escribir (las filas 3-4 son tuyas: solo se ponen las etiquetas)
  if(last>=6){ var lim=sh.getRange(6,1,last-5,nC); lim.clear(); lim.clearNote(); lim.clearDataValidations(); }
  sh.getRange('A1').setValue(CAMP_VACAS).setFontSize(16).setFontWeight('bold').setFontColor(HEAD);
  sh.getRange('C1').setValue('Objetivo: limpiar la vaca no productiva mientras la vaca vale.')
    .setFontWeight('bold').setFontColor(CALC);
  sh.getRange('A3').setValue('Precio vaca ($/kg vivo)'); sh.getRange('C3').setValue('Fecha del precio');
  sh.getRange('A4').setValue('Meta: vacas a vender');    sh.getRange('C4').setValue('Contar ventas desde');
  sh.getRange('B3').setNumberFormat('$ #,##0').setBackground(AMARILLO);
  sh.getRange('D3').setNumberFormat('dd/mm/yyyy').setBackground(AMARILLO);
  sh.getRange('B4').setNumberFormat('#,##0').setBackground(AMARILLO);
  sh.getRange('D4').setNumberFormat('dd/mm/yyyy').setBackground(AMARILLO);
  if(!esFecha_(ent[1][3])) sh.getRange('D4').setValue(desde);
  sh.getRange('E3').setValue('Fuente: Mercado de Cañuelas, categoría Vacas, columna Prom. '+
    '(ganaderiaynegocios.com/precios-mercado-agroganadero-canuelas)').setFontSize(9).setFontColor('#888');

  var avance=meta>0?vend.cab/meta:'';
  sh.getRange(6,1,1,6).setValues([['No productivas hoy','Kg estimados','Valor estimado',
    'Vendidas desde '+fmt_(desde),'Kg vendidos','Avance vs meta']])
    .setFontWeight('bold').setFontColor('#FFF').setBackground(HEAD).setWrap(true);
  sh.getRange(7,1,1,6).setValues([[tot.cab,tot.kg,precio?tot.valor:'',vend.cab,vend.kg,avance]]);
  sh.getRange(7,1,1,2).setNumberFormat('#,##0'); sh.getRange(7,3).setNumberFormat('$ #,##0');
  sh.getRange(7,4,1,2).setNumberFormat('#,##0'); sh.getRange(7,6).setNumberFormat('0%');
  sh.getRange(7,1,1,6).setFontWeight('bold').setFontSize(12);
  var det=[]; for(var mes in vend.meses) det.push(mes+': '+vend.meses[mes]+' cab');
  sh.getRange(7,4).setNote('Movimientos Ganaderos, razón Venta, categorías '+VAC_CATS.join(', ')+'.\n'+
    (det.length?det.join('\n'):'Sin ventas en el período.')+
    (vend.sinPeso?'\n'+vend.sinPeso+' cabezas vendidas sin peso cargado: no suman kg.':''));
  if(!precio) sh.getRange(7,3).setValue('cargá el precio en B3').setFontSize(9).setFontWeight('normal');
  if(enServ) sh.getRange(8,1).setValue('Además hay '+enServ+' vacías dentro de rodeos en servicio: '+
    'se definen en el tacto y no se cuentan acá.').setFontSize(9).setFontColor('#888');

  var hs=[]; for(var c=0;c<nC;c++){ hs.push(VAC_COLS[c].h); sh.setColumnWidth(c+1,VAC_COLS[c].w); }
  sh.getRange(VAC_HDR,1,1,nC).setValues([hs]).setFontWeight('bold').setFontColor('#FFF').setWrap(true);
  for(var c2=0;c2<nC;c2++)
    sh.getRange(VAC_HDR,c2+1).setBackground(VAC_COLS[c2].o==='MAN'?HEAD:IMPORT);
  sh.setFrozenRows(VAC_HDR);

  if(filas.length){
    var out=[], notas=[];
    for(var x=0;x<filas.length;x++){
      out.push(filas[x].f);
      var nr=[]; for(var y=0;y<nC;y++) nr.push(y===4?filas[x].nota:''); notas.push(nr);
    }
    var rg=sh.getRange(VAC_INI,1,out.length,nC);
    rg.setValues(out).setNotes(notas);
    for(var z=0;z<nC;z++){
      var cr=sh.getRange(VAC_INI,z+1,out.length,1).setNumberFormat(VAC_COLS[z].f);
      if(VAC_COLS[z].o==='MAN') cr.setBackground(AMARILLO);
      if(z===7) cr.setWrap(true).setFontSize(9);
    }
    sh.getRange(VAC_INI,9,out.length,1).setDataValidation(SpreadsheetApp.newDataValidation()
      .requireValueInList(VAC_DECISION,true).setAllowInvalid(true).build());
    var rt=VAC_INI+out.length;
    sh.getRange(rt,1,1,7).setValues([['TOTAL','','',tot.cab,'',tot.kg,precio?tot.valor:'']])
      .setFontWeight('bold').setBackground(VERDE);
    sh.getRange(rt,4).setNumberFormat('#,##0'); sh.getRange(rt,6).setNumberFormat('#,##0');
    sh.getRange(rt,7).setNumberFormat('$ #,##0');
  } else {
    sh.getRange(VAC_INI,1).setValue('FieldData no tiene vacas no productivas.').setFontColor('#888');
  }
  return {cab:tot.cab, kg:tot.kg, valor:precio?tot.valor:'', vendidas:vend.cab, kgVend:vend.kg,
          avance:avance, precio:precio, fechaPrecio:fPrecio, desde:desde, enServicio:enServ};
}

function campOrdenMotivo_(m){
  for(var i=0;i<VAC_ORDEN.length;i++) if(m.indexOf(VAC_ORDEN[i])===0) return i;
  return VAC_ORDEN.length;
}

function campPesos_(){
  var ps=leer_('FD_PESAJES'), hoy=hoy_(), pot={}, cat={};
  for(var i=0;i<ps.length;i++){
    var f=ps[i]['Fecha'], p=ps[i]['Potrero'], c=ps[i]['Categoría Animal'];
    var kg=num_(ps[i]['Peso Promedio (kg)']), q=num_(ps[i]['Cantidad'])||1;
    if(!esFecha_(f)||!c||f>hoy||kg<150||kg>900) continue;     // fuera de rango = error de carga
    var kc=norm_(c), dd=difDias_(hoy,f);
    if(dd<=365){ var a=cat[kc]||(cat[kc]={kg:0,q:0,n:0}); a.kg+=kg*q; a.q+=q; a.n++; }
    if(p&&dd<=180){
      var kp=norm_(p)+'|'+kc;
      if(!pot[kp]||f>pot[kp].f) pot[kp]={f:f,kg:kg,pot:String(p)};
    }
  }
  return {pot:pot,cat:cat};
}

function campPeso_(P,k,categoria){
  var kc=norm_(categoria), x=P.pot[k+'|'+kc];
  if(x) return {kg:Math.round(x.kg), txt:'Último pesaje en '+x.pot+' del '+fmt_(x.f)+'.'};
  var a=P.cat[kc];
  if(a&&a.q>0) return {kg:Math.round(a.kg/a.q),
    txt:'Sin pesaje en este potrero: promedio de '+categoria+' de los últimos 12 meses ('+a.n+' pesajes).'};
  return {kg:0, txt:'Sin pesajes de '+categoria+' en los últimos 12 meses.'};
}

function campVentas_(desde){
  var mov=leer_('FD_MOVIMIENTOS'), hoy=hoy_(), out={cab:0,kg:0,sinPeso:0,meses:{}};
  for(var i=0;i<mov.length;i++){
    var f=mov[i]['Fecha'], raz=norm_(mov[i]['Razón']||''), t=mov[i]['Tipo de Animal'];
    if(!esFecha_(f)||f<desde||f>hoy||raz.indexOf('venta')<0||!enLista_(t,VAC_CATS)) continue;
    var q=Math.abs(num_(mov[i]['Cantidad de Animales'])), kg=num_(mov[i]['Peso Promedio (kg)']);
    out.cab+=q;
    if(kg>150&&kg<900) out.kg+=q*kg; else out.sinPeso+=q;
    var mes=fmt_(f).substring(3);
    out.meses[mes]=(out.meses[mes]||0)+q;
  }
  return out;
}

/** Deja visibles solo RESUMEN GENERAL, el SERVICIO de la campaña actual y VACAS A VENDER. */
function campanaSimplificar(){
  var ss=SpreadsheetApp.getActiveSpreadsheet();
  campanaActualizar();
  var orden=[CAMP_RESUMEN, CAMP_PREFIJO+campEtiqueta_(servicio_()), CAMP_VACAS];
  for(var i=0;i<orden.length;i++){
    var sh=ss.getSheetByName(orden[i]);
    if(!sh) continue;
    sh.showSheet(); ss.setActiveSheet(sh); ss.moveActiveSheet(i+1);
  }
  ss.setActiveSheet(ss.getSheetByName(CAMP_RESUMEN));
  var hs=ss.getSheets();
  for(var j=0;j<hs.length;j++) if(orden.indexOf(hs[j].getName())<0) hs[j].hideSheet();
  try{ SpreadsheetApp.getUi().alert('Quedan visibles: '+orden.join(' · ')+'.\n\n'+
    'Las demás están ocultas, no borradas: clic derecho en la barra de hojas → Mostrar.'); }catch(e){}
}

// ========================================================= AUXILIARES ====

/** Las fechas posteriores a hoy en FieldData son errores de carga: no se usan. */
function campMin_(a,b){ return a<b?a:b; }

function campTxt_(v){ return (v===null||v===undefined)?'':String(v).trim(); }

function campFecha_(s){
  if(!s) return '';
  var p=String(s).split('-');
  return new Date(Number(p[0]),Number(p[1])-1,Number(p[2]));
}

function campPct_(v,def){
  if(v===''||v===null||v===undefined) return def;
  var x=(typeof v==='number')?v:parseFloat(String(v).replace('%','').replace(',','.'));
  if(isNaN(x)) return def;
  if(typeof v!=='number'||x>1) x=x/100;
  return x;
}

/** Fecha de referencia del tacto: la más temprana entre IATF y largada. */
function campRef_(row,srv){
  var a=row[CK.F_IATF-1], b=row[CK.LARGADA-1], r=null;
  if(esFecha_(a)) r=dia_(a);
  if(esFecha_(b)&&(!r||dia_(b)<r)) r=dia_(b);
  return r||srv.ini;
}

function campSer_(v){
  if(esFecha_(v)) return Utilities.formatDate(v,SpreadsheetApp.getActiveSpreadsheet()
    .getSpreadsheetTimeZone(),'yyyy-MM-dd');
  if(typeof v==='number') return String(Math.round(v*1e6)/1e6);
  return String(v);
}

/** Vacía, o la llenó el script y nadie la tocó desde entonces. */
function campEditable_(valor,nota){
  if(valor===''||valor===null||valor===undefined) return true;
  var m=String(nota||'').match(/\(FD=([^)\n]+)\)/);
  return !!m&&m[1]===campSer_(valor);
}

function campAuto_(row,notas,k,valor,txt){
  row[CK[k]-1]=valor;
  notas[CK[k]-1]=CAMP_MARCA+' (FD='+campSer_(valor)+')\n'+txt+
    '\nSi lo corregís a mano, el script no lo vuelve a tocar.';
}

function campNota_(n){
  if(!n) return '';
  return fmt_(n.fecha)+' · '+n.origen+': '+n.txt;
}

/** Orden natural: "2 Cancha" antes que "10 A…". */
function campOrden_(a,b){
  var na=parseInt(a,10), nb=parseInt(b,10);
  if(!isNaN(na)&&!isNaN(nb)&&na!==nb) return na-nb;
  if(isNaN(na)!==isNaN(nb)) return isNaN(na)?1:-1;
  var x=norm_(a), y=norm_(b);
  return x<y?-1:(x>y?1:0);
}

function campEtapa_(srv,hoy){
  var gest=num_(cfg_('DIAS_GESTACION',283))||283;
  var dest=num_(cfg_('EDAD_DESTETE_DIAS',200))||200;
  var tIni=masDias_(srv.fin,30), tFin=masDias_(srv.fin,140);
  var pIni=masDias_(srv.ini,gest-20), pFin=masDias_(srv.fin,gest+20);
  var dIni=masDias_(srv.ini,gest+dest-20), dFin=masDias_(srv.fin,gest+dest+20);
  if(hoy<srv.ini) return 'antes del servicio · faltan '+difDias_(srv.ini,hoy)+' días';
  if(hoy<=srv.fin) return 'servicio · día '+(difDias_(hoy,srv.ini)+1)+' de '+(difDias_(srv.fin,srv.ini)+1);
  if(hoy<tIni) return 'gestación · tacto desde el '+fmt_(tIni);
  if(hoy<=tFin) return 'tacto';
  if(hoy<pIni) return 'gestación · parición desde el '+fmt_(pIni);
  if(hoy<=pFin) return 'parición';
  if(hoy<dIni) return 'cría al pie · destete desde el '+fmt_(dIni);
  if(hoy<=dFin) return 'destete';
  return 'cerrada';
}

function campanaAyuda(){
  var h='<div style="font:13px/1.5 Arial;padding:6px">'+
  '<h3 style="margin:0 0 8px">Hoja SERVICIO</h3>'+
  '<p><b>Una fila por rodeo.</b> La clave es la letra: no cambia aunque el rodeo se mude.</p>'+
  '<p><b>Amarillo = tuyo.</b> El script nunca lo escribe.</p>'+
  '<p><b>Vientres, largada, juntada, tacto y destete</b> salen de FieldData. Se llenan solo si '+
  'la celda está vacía o la había llenado el script; cada dato automático tiene una nota con '+
  'de dónde salió. Si lo corregís, el script no lo vuelve a pisar. Para que lo recalcule, '+
  'borrá la celda.</p>'+
  '<p><b>Para que la largada y la juntada salgan solas</b>, cada movimiento de toros tiene que '+
  'estar cargado en FieldData como cambio de potrero.</p>'+
  '<p><b>Sumar un rodeo:</b> escribí la letra en la primera fila vacía debajo del último.</p>'+
  '<p><b>Fusionar dos rodeos:</b> en el que se absorbe, poné en FUSIONADO EN la letra del que '+
  'queda. Esa fila se congela y sus vientres se suman al % destete del otro.</p>'+
  '<p><b>Debajo de los rodeos</b> todo lo escribe el script, salvo TOROS CAMPO de la reserva.</p>'+
  '<p><b>Campaña nueva:</b> cambiá SERVICIO_INICIO y SERVICIO_FIN en CONFIG. La próxima '+
  'actualización crea la hoja nueva con las mismas letras y potreros; la anterior sigue '+
  'actualizándose hasta el destete (oculta: su línea queda en RESUMEN GENERAL).</p>'+
  '<h3 style="margin:14px 0 8px">Hoja VACAS A VENDER</h3>'+
  '<p>Vacas CUT, Rechazos y Vacías que no están en un rodeo de servicio (o que ya se '+
  'tactaron vacías), potrero por potrero. Las vacías de un rodeo en servicio no entran '+
  'hasta el tacto.</p>'+
  '<p><b>Cargá arriba el precio de la vaca</b> ($/kg vivo, Cañuelas) y la meta de cabezas a '+
  'vender. Las ventas salen solas de FieldData desde la fecha que pongas.</p>'+
  '<p>DECISIÓN, FECHA SALIDA y OBS son tuyas. Si un lote desaparece de FieldData y tenía '+
  'decisión cargada, queda como "Ya no figura" hasta que borres la fila.</p></div>';
  SpreadsheetApp.getUi().showModalDialog(HtmlService.createHtmlOutput(h).setWidth(520).setHeight(520),
    'Campaña · cómo funciona');
}
