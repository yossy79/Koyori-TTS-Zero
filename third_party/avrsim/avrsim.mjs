// SPDX-License-Identifier: Apache-2.0
// ATmega328P (Uno) と ATmega32U4 (Leonardo) の簡易シミュレータ。チップはベクタ表の長さで見分ける。
// クロック数を数え、タイマー0と16kHzのタイマー (2または3)、UARTまたはUSBシリアル、PWM値の書き込みを扱う。
// USBは、接続直後に設定とポートのオープンを済ませ、1msごとにSOF割り込みを起こすPCを模したもの。
import fs from 'node:fs';
export function loadHex(f){const b=new Uint8Array(32768).fill(255);for(const l of fs.readFileSync(f,'utf8').split(/\r?\n/)){if(l[0]!==':')continue;const h=Buffer.from(l.slice(1),'hex');if(h[3]===0)b.set(h.subarray(4,4+h[0]),h[1]<<8|h[2])}return b}
export class AVR{
 constructor(flash){this.f=flash;this.w=new Uint16Array(flash.buffer);this.u4=Array.from({length:17},(_,k)=>this.w[52+2*k]).every(x=>x===0x940c);this.ram=this.u4?0xb00:0x900;this.d=new Uint8Array(this.ram);this.pc=0;this.t=0;this.op=new Array(0x4000);this.minSP=this.ram-1;this.usb=null;this.tx=[];this.rx=[];this.pwm=[];this.i=0;this.t0=0;this.t2=0;this.t2next=Infinity;this.t0next=16384;this.rxNext=0;this.onRead=null;this.watch=-1;
  this.C=this.Z=this.N=this.V=this.S=this.H=this.T=0;this.d[0x5d]=0xff;this.d[0x5e]=this.ram-1>>8;this.d[0xc0]=0x20;this.bad=null}
 get sp(){return this.d[0x5d]|this.d[0x5e]<<8} set sp(v){this.d[0x5d]=v;this.d[0x5e]=v>>8;if(v<this.minSP)this.minSP=v}
 sreg(){return this.C|this.Z<<1|this.N<<2|this.V<<3|this.S<<4|this.H<<5|this.T<<6|this.i<<7}
 setSreg(v){this.C=v&1;this.Z=v>>1&1;this.N=v>>2&1;this.V=v>>3&1;this.S=v>>4&1;this.H=v>>5&1;this.T=v>>6&1;this.i=v>>7&1}
 // ---- USB (32U4)。端点0: 制御、2: 受信、3: 送信 ----
 attach(){if(!this.usb)this.usb={sof:this.t+16000,n:0,setup:[],out:[],in:[]}}
 fill(){const u=this.usb;if(!u.out.length&&this.rx.length)u.out=this.rx.splice(0,64)}
 usbRd(a){const u=this.usb,e=this.d[0xe9];if(!u)return this.d[a];if(e===2)this.fill();const q=[u.setup,[],u.out,u.in][e]||[];
  if(a===0xf2)return q.length;if(a===0xf1)return q.shift()||0;return e===0?1|(u.pend?8:0):e===2?(q.length?0x20:0):1|(q.length<64?0x20:0)}
 usbWr(a,v){const u=this.usb,e=this.d[0xe9];if(!u)return;if(a===0xf1){if(e===3)u.in.push(v);return}
  if(e===0){if(!(v&8))u.pend=0}else if(!(v&0x80)){if(e===3){this.tx.push(...u.in);u.in=[]}else if(e===2)u.out=[]}}
 usbPoll(){const u=this.usb,d=this.d;if(this.t>=u.sof){u.sof+=16000;u.n++;if(u.n===2)d[0xe1]|=8;else if(u.n>2)d[0xe1]|=4;
   const s={5:[0,9,1,0,0,0,0,0],8:[0x21,0x22,3,0,0,0,0,0]}[u.n]||(this.ctl&&u.n%this.ctl===0?[0x21,0x22,3,0,0,0,0,0]:null);if(s){u.setup=s;u.pend=1}}
  if(d[0xe1]&d[0xe2]){this.irq(0x14);return 1}if(u.pend){this.irq(0x16);return 1}return 0}
 rd(a){if(a>=this.ram)throw Error('範囲外の読み出し '+a.toString(16)+' pc '+(this.pc*2).toString(16));if(a===this.watch)this.onRead(this);
  if(this.u4){if(a===0x49)return this.d[a]|1;if(a===0xe8||a===0xf1||a===0xf2)return this.usbRd(a)}
  switch(a){case 0x5f:return this.sreg();case 0x46:return Math.floor(this.t/64)&255;case 0x35:return this.t>=this.t0next?1:0;case 0xc6:{this.d[0xc0]&=0x7f;return this.d[0xc6]}case 0xc0:return this.d[0xc0]|0x60}return this.d[a]}
 wr(a,v){if(a>=this.ram||a<0)throw Error('範囲外の書き込み '+a.toString(16)+' pc '+(this.pc*2).toString(16));
  if(this.u4)switch(a){case 0xe8:case 0xf1:this.usbWr(a,v);return;case 0xe1:this.d[a]&=v;return;case 0xe2:this.d[a]=v;if(v)this.attach();return;case 0x38:return;
   case 0x94:this.t2next=this.t+(this.d[0x98]|this.d[0x99]<<8)+1-(this.d[0x95]<<8|v);break}
  switch(a){case 0x5f:this.setSreg(v);return;case 0xc6:this.tx.push(v);return;case 0x88:this.pwm.push([this.t,v]);break;case 0xb2:if(!this.u4)this.t2next=this.t+(this.d[0xb3]+1-v)*8;break;case 0x37:return;case 0x84:this.t1zero=this.t+1-v;break;
   case 0xb3:if(!this.u4)this.t2next=this.t+(v+1)*8;break;case 0xc0:return}this.d[a]=v;if(a===0x5d||a===0x5e){const s=this.sp;if(s<this.minSP&&s>0x100)this.minSP=s}}
 push(v){const s=this.sp;if(s<0x100)throw Error('スタックあふれ');this.d[s]=v;this.sp=s-1} pop(){const s=this.sp+1;this.sp=s;return this.d[s]}
 pushPC(p){this.push(p&255);this.push(p>>8)} popPC(){const h=this.pop();return h<<8|this.pop()}
 fl(r){this.N=r>>7&1;this.Z=r===0?1:0;this.S=this.N^this.V}
 add(a,b,c){const r=a+b+c;this.C=r>>8;this.H=((a&15)+(b&15)+c)>>4;const q=r&255;this.V=((a^q)&(b^q))>>7&1;this.fl(q);return q}
 sub(a,b,c,k){const r=a-b-c,q=r&255;this.C=r<0?1:0;this.H=(a&15)-(b&15)-c<0?1:0;this.V=((a^b)&(a^q))>>7&1;const z=this.Z;this.fl(q);if(k)this.Z=this.Z&z;return q}
 logic(r){this.V=0;this.fl(r);return r}
 irq(v){this.isr=1;this.pushPC(this.pc);this.i=0;this.pc=v;this.t+=4}
 poll(){ // 割り込み
  const d=this.d;if(this.u4){if(this.usb&&this.usbPoll())return;
   if(this.t>=this.t0next&&d[0x6e]&1){this.t0next+=16384;this.irq(0x2e);return}
   if(this.t>=this.t2next){this.t2next+=(d[0x98]|d[0x99]<<8)+1;if(d[0x71]&2)this.irq(0x40)}return}
  if(d[0x70]&2&&this.t>=this.t2next){this.t2next+=(d[0xb3]+1)*8;this.irq(0x0e);return}
  if(this.t>=this.t2next&&!(d[0x70]&2))this.t2next+=(d[0xb3]+1)*8;
  if(this.t>=this.t0next){if(d[0x6e]&1){this.t0next+=16384;this.irq(0x20);return}}
  if(this.rx.length&&this.t>=this.rxNext&&d[0xc1]&0x80){d[0xc6]=this.rx.shift();d[0xc0]|=0x80;this.rxNext=this.t+1389;this.irq(0x24);return}
  if(d[0xc1]&0x20)this.irq(0x26)}
 run(until){const w=this.w;while(!until(this)){for(let k=0;k<64;k++){if(this.i&&this.hold!==1)this.poll();this.hold=0;let f=this.op[this.pc];if(!f)f=this.op[this.pc]=this.dec(this.pc);f()}}}
 dec(p){const s=this,d=this.d,o=this.w[p],n=this.w[p+1],nx=p+1;const D=o>>4&31,Rr=(o&15)|(o>>5&16),h=16+(o>>4&15),K=(o&15)|(o>>4&0xf0);
  const two=q=>{const e=s.w[q];return (e&0xfe0f)===0x9000||(e&0xfe0f)===0x9200||(e&0xfe0c)===0x940c};
  const skip=c=>{if(c){const l=two(nx)?2:1;s.pc=nx+l;s.t+=1+l}else{s.pc=nx;s.t+=1}};
  const op=(c,g)=>()=>{g();s.pc=nx;s.t+=c};const X=r=>d[r]|d[r+1]<<8,SX=(r,v)=>{d[r]=v;d[r+1]=v>>8};
  if(o===0)return op(1,()=>{});
  switch(o>>10){case 1:return op(1,()=>s.sub(d[D],d[Rr],s.C,1));case 2:return op(1,()=>{d[D]=s.sub(d[D],d[Rr],s.C,1)});case 3:return op(1,()=>{d[D]=s.add(d[D],d[Rr],0)});case 4:return ()=>skip(d[D]===d[Rr]);
   case 5:return op(1,()=>s.sub(d[D],d[Rr],0));case 6:return op(1,()=>{d[D]=s.sub(d[D],d[Rr],0)});case 7:return op(1,()=>{d[D]=s.add(d[D],d[Rr],s.C)});case 8:return op(1,()=>{d[D]=s.logic(d[D]&d[Rr])});case 9:return op(1,()=>{d[D]=s.logic(d[D]^d[Rr])});case 10:return op(1,()=>{d[D]=s.logic(d[D]|d[Rr])});case 11:return op(1,()=>{d[D]=d[Rr]})}
  const mul=(v,f)=>{v&=0xffff;s.C=v>>15&1;if(f)v=v<<1&0xffff;s.Z=v?0:1;d[0]=v;d[1]=v>>8},g=v=>v<<24>>24;
  if(o>>10===39)return op(2,()=>mul(d[D]*d[Rr]));
  switch(o>>8){case 1:return op(1,()=>{const a=(o>>4&15)*2,b=(o&15)*2;d[a]=d[b];d[a+1]=d[b+1]});case 2:return op(2,()=>mul(g(d[h])*g(d[16+(o&15)])));
   case 3:{const a=16+(o>>4&7),b=16+(o&7);switch(o&0x88){case 0:return op(2,()=>mul(g(d[a])*d[b]));case 8:return op(2,()=>mul(d[a]*d[b],1));case 0x80:return op(2,()=>mul(g(d[a])*g(d[b]),1));default:return op(2,()=>mul(g(d[a])*d[b],1))}}
   case 0x96:case 0x97:{const r=24+(o>>4&3)*2,k=(o&15)|(o>>2&0x30),sb=o>>8&1;return op(2,()=>{const a=X(r),q=(sb?a-k:a+k),v=q&0xffff;s.C=q<0||q>0xffff?1:0;s.V=(sb?(a&~v):(~a&v))>>15&1;s.N=v>>15;s.Z=v?0:1;s.S=s.N^s.V;SX(r,v)})}
   case 0x98:case 0x9a:{const a=32+(o>>3&31),b=1<<(o&7);return op(2,()=>s.wr(a,o&0x200?s.rd(a)|b:s.rd(a)&~b))}
   case 0x99:case 0x9b:{const a=32+(o>>3&31),b=1<<(o&7);return ()=>skip(!!(s.rd(a)&b)===(o>>8===0x9b))}}
  switch(o>>12){case 3:return op(1,()=>s.sub(d[h],K,0));case 4:return op(1,()=>{d[h]=s.sub(d[h],K,s.C,1)});case 5:return op(1,()=>{d[h]=s.sub(d[h],K,0)});case 6:return op(1,()=>{d[h]=s.logic(d[h]|K)});case 7:return op(1,()=>{d[h]=s.logic(d[h]&K)});case 14:return op(1,()=>{d[h]=K});
   case 12:case 13:{const k=(o&0xfff)<<20>>20;return ()=>{if(o>>12===13){s.pushPC(nx);s.t+=1}s.pc=nx+k&0x3fff;s.t+=2}}
   case 8:case 10:{const q=(o&7)|(o>>7&0x18)|(o>>8&0x20),b=o&8?28:30;return o&0x200?op(2,()=>s.wr(X(b)+q,d[D])):op(2,()=>{d[D]=s.rd(X(b)+q)})}
   case 11:{const a=32+((o&15)|(o>>5&0x30));return o&0x800?op(1,()=>s.wr(a,d[D])):op(1,()=>{d[D]=s.rd(a)})}
   case 15:{const b=o&7;if(!(o&0x800)){const k=(o>>3&127)<<25>>25,c=o&0x400?0:1,F=['C','Z','N','V','S','H','T','i'][b];return ()=>{if(s[F]===c){s.pc=nx+k;s.t+=2}else{s.pc=nx;s.t+=1}}}
    if(!(o&0x400))return o&0x200?op(1,()=>{s.T=d[D]>>b&1}):op(1,()=>{});
    return ()=>skip((d[D]>>b&1)===(o>>9&1))}}
  if((o&0xfe08)===0xf800)return op(1,()=>{d[D]=d[D]&~(1<<(o&7))|s.T<<(o&7)});
  if((o&0xfc00)===0x9000){const st=o&0x200,m=o&15;
   if(m===0)return ()=>{if(st)s.wr(n,d[D]);else d[D]=s.rd(n);s.pc=p+2;s.t+=2};
   if(m===15)return st?op(2,()=>s.push(d[D])):op(2,()=>{d[D]=s.pop()});
   if(!st&&(m===4||m===5))return op(3,()=>{const z=X(30);d[D]=s.f[z&0x7fff];if(m===5)SX(30,z+1)});
   const b={1:30,2:30,9:28,10:28,12:26,13:26,14:26}[m];if(b){const pre=(m&3)===2,post=(m&3)===1;return op(2,()=>{let a=X(b);if(pre)SX(b,a=a-1&0xffff);const v=st?d[D]:0;if(st)s.wr(a,v);else{const y=s.rd(a);if(post)SX(b,a+1);d[D]=y;return}if(post)SX(b,a+1)})}}
  if((o&0xfe00)===0x9400){switch(o&15){case 0:return op(1,()=>{d[D]=s.logic(~d[D]&255);s.C=1});case 1:return op(1,()=>{d[D]=s.sub(0,d[D],0)});case 2:return op(1,()=>{d[D]=d[D]<<4|d[D]>>4});
    case 3:return op(1,()=>{const v=d[D]+1&255;s.V=v===128?1:0;s.fl(v);d[D]=v});case 10:return op(1,()=>{const v=d[D]-1&255;s.V=v===127?1:0;s.fl(v);d[D]=v});
    case 5:case 6:case 7:return op(1,()=>{const a=d[D],v=a>>1|((o&15)===5?a&128:(o&15)===7?s.C<<7:0);s.C=a&1;s.N=v>>7;s.V=s.N^s.C;s.fl(v);d[D]=v});
    case 12:case 13:return ()=>{s.pc=n;s.t+=3};case 14:case 15:return ()=>{s.pushPC(p+2);s.pc=n;s.t+=4}}
   if((o&0xff8f)===0x9408||(o&0xff8f)===0x9488){const F=['C','Z','N','V','S','H','T','i'][o>>4&7],v=o&0x80?0:1;return op(1,()=>{if(F==='i'&&v&&!s.i)s.hold=1;s[F]=v})}
   switch(o){case 0x9409:return ()=>{s.pc=X(30);s.t+=2};case 0x9509:return ()=>{s.pushPC(nx);s.pc=X(30);s.t+=3};case 0x9508:return ()=>{s.pc=s.popPC();s.t+=4};case 0x9518:return ()=>{s.isr=0;s.pc=s.popPC();s.i=1;s.hold=1;s.t+=4};case 0x95a8:return op(1,()=>{});case 0x9588:return op(1,()=>{});case 0x95c8:return op(3,()=>{d[0]=s.f[X(30)&0x7fff]})}}
  return ()=>{throw Error('未対応の命令 '+o.toString(16)+' @'+(p*2).toString(16))}}
}
