// SPDX-License-Identifier: Apache-2.0
// UART RX is polled. Supply bytes at 115200 baud, with no receive IRQ.
// Keep one emulated chip running for the full session, including error cases.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
import {AVR,loadHex} from '../third_party/avrsim/avrsim.mjs';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../build/',import.meta.url));
const file=n=>path.join(root,n);
const flash=loadHex(file('zero.hex'));
const listing=fs.readFileSync(file('symbols.txt'),'ascii');
const sym=Object.fromEntries(listing.trim().split(/\r?\n/).map(l=>[l.split(/\s+/).at(-1),parseInt(l,16)]));
assert(flash.slice(32256).every(x=>x===255) && sym._etext<=32256);
const a=new AVR(flash);
assert(!a.u4);
const meta={flash:sym._etext,static:sym.__bss_end-sym.__bss_start,
  sha256:createHash('sha256').update(fs.readFileSync(file('zero.hex'))).digest('hex'),tests:[]};
function until(msg,limit){
 const count=a.tx.length;
 a.run(s=>s.tx.length>=count+msg.length||s.t>=limit);
 assert.equal(Buffer.from(a.tx.slice(count)).toString(),msg);
}
until("READY\n",5000000);
assert.equal(a.pwm.length,126);
a.watch=0xc0;
const greet='コンニチワ^、コヨリ^デス。キョ^ーワ|イー^|テ^ンキデスネ。';
for (const [id,text,ok,eol] of [
 ['auto','i^ma,konobade^|shabe^qteimasu.',1],
 ['auto2','konnichiwa^,koyori^desu,kyo^owa|i^i|te^nkidesune.',1],
 ['auto3','akamaki^gami,aomaki^gami,kimaki^gami.',1],
 ['kanji','こんにちは、今日は',0],['over','a'.repeat(512),0],['bad','ky',0],
 ['truncated',Buffer.from([0xe3,0x81]),0],['none','。、',0],['spaces','   ',0],
 ['short','あ。',1],['roman',"koyori^desu.",1,'\r'],['kana','こより^です。',1],
 ['greet',greet,1],['train','キップヲ^|カッテ^、キューコーニ^|ノリマ^ス。',1],
 ['mixed','アルディーノ、uno.',0],['live','いま、コノバデ|しゃべっていま^す。',1],
 ['max',' '.repeat(510)+'a',1],['again',greet,1]]){
    const input=Buffer.concat([Buffer.from(text),Buffer.from(eol||'\n')]);
    let ix=0,next=a.t+1389,last;
    const start=a.pwm.length,t=a.t;
    a.onRead=s=>{
        if(s.t>=next && ix<input.length && !(s.d[0xc0]&128) && (s.d[0xc1]&16)){
           s.d[0xc6]=input[ix++]; s.d[0xc0]|=128; next+=1389; last=s.t;
        }
    };
    until(ok?'PLAY\nDONE\nREADY\n':'ERR\nREADY\n',a.t+150000000);
    assert.equal(ix,input.length);
    const rows=a.pwm.slice(start);
    if(!ok){assert.equal(rows.length,0);meta.tests.push({id,rejected:true});continue}
    assert.equal(rows.pop()[1],125);
    const ref=spawnSync(file(process.platform==='win32'?'zero-host.exe':'zero-host'),[],{input:Buffer.from(text),maxBuffer:1e7});
    assert.equal(ref.status,0,ref.error?.message);
    const clean=ref.stdout.subarray(ref.stdout.findIndex(x=>x!==125));
    const pcm=Buffer.from(rows.map(r=>r[1]));
    assert(pcm.equals(clean),id+' differs '+pcm.length+' vs '+clean.length);
    const tick=i=>Math.floor((rows[i][0]-a.t1zero)/250);
    for(let i=1;i<rows.length;i++) assert.equal(tick(i)-tick(i-1),4);
    assert.equal(a.d[sym.underrun&65535],0);
    const test={id,bytes:input.length-1,samples:pcm.length,seconds:pcm.length/16000,
        fromNewline_ms:(rows[0][0]-last)/16000,fromFirstByte_ms:(rows[0][0]-t)/16000,
        missed:0,stack:a.ram-1-a.minSP,matched:true};
    meta.tests.push(test);
    fs.writeFileSync(file(id+'.u8'),pcm);
    console.log(id,test.fromNewline_ms,test.seconds,test.stack);
}
assert(fs.readFileSync(file('kana.u8')).equals(fs.readFileSync(file('roman.u8'))));
assert(fs.readFileSync(file('greet.u8')).equals(fs.readFileSync(file('again.u8'))));
meta.peak=meta.static+a.ram-1-a.minSP;
console.log('Flash',meta.flash,'peak RAM',meta.peak);
fs.writeFileSync(file('serial-test.json'),JSON.stringify(meta,null,2));
