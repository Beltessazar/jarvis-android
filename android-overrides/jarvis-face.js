/**
 * JARVIS Face — procedural holographic dot-matrix face.
 * Canvas 2D, no dependencies or external assets.
 */
(function (root, factory) {
  const JarvisFace = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = JarvisFace;
  if (root) root.JarvisFace = JarvisFace;
})(typeof window !== "undefined" ? window : globalThis, function () {
  "use strict";
  class JarvisFace {
    constructor(container, options = {}) {
      if (!container || typeof container.appendChild !== "function") throw new Error("JarvisFace: container inválido.");
      this.container = container;
      this.options = Object.assign({color:"#19cfff",glow:true,pointSpacing:7,pointRadius:1.15,blinkMinMs:2600,blinkMaxMs:5200,maxDpr:2}, options);
      this.canvas=document.createElement("canvas");
      this.canvas.setAttribute("aria-label","Rosto holográfico do JARVIS");
      this.canvas.setAttribute("role","img");
      this.canvas.style.cssText="display:block;width:100%;height:100%;background:transparent";
      this.ctx=this.canvas.getContext("2d",{alpha:true});
      this.container.appendChild(this.canvas);
      this.speaking=false;this.voiceLevel=0;this.smoothedLevel=0;this.blink=0;this.lastTime=0;this.destroyed=false;
      this.nextBlinkAt=performance.now()+this.randomBlinkDelay();
      this.resizeObserver=typeof ResizeObserver!=="undefined"?new ResizeObserver(()=>this.resize()):null;
      if(this.resizeObserver)this.resizeObserver.observe(this.container);
      else window.addEventListener("resize",this._resizeHandler=()=>this.resize());
      this.resize();this._frame=this._frame.bind(this);this.raf=requestAnimationFrame(this._frame);
    }
    setSpeaking(value){this.speaking=!!value;if(!this.speaking)this.voiceLevel=0;}
    setVoiceLevel(value){this.voiceLevel=Math.max(0,Math.min(1,Number(value)||0));if(this.voiceLevel>.025)this.speaking=true;}
    setColor(value){this.options.color=value||"#19cfff";}
    randomBlinkDelay(){return this.options.blinkMinMs+Math.random()*(this.options.blinkMaxMs-this.options.blinkMinMs);}
    resize(){const r=this.container.getBoundingClientRect();if(!r.width||!r.height)return;this.dpr=Math.min(window.devicePixelRatio||1,this.options.maxDpr);this.width=r.width;this.height=r.height;this.canvas.width=Math.round(this.width*this.dpr);this.canvas.height=Math.round(this.height*this.dpr);this.ctx.setTransform(this.dpr,0,0,this.dpr,0,0);}
    destroy(){this.destroyed=true;cancelAnimationFrame(this.raf);if(this.resizeObserver)this.resizeObserver.disconnect();if(this._resizeHandler)window.removeEventListener("resize",this._resizeHandler);if(this.canvas.parentNode)this.canvas.parentNode.removeChild(this.canvas);}
    _frame(now){if(this.destroyed)return;const dt=this.lastTime?Math.min(.05,(now-this.lastTime)/1000):0;this.lastTime=now;this.update(now,dt);this.draw(now);this.raf=requestAnimationFrame(this._frame);}
    update(now,dt){if(now>=this.nextBlinkAt&&this.blink<=0){this.blink=1;this.nextBlinkAt=now+this.randomBlinkDelay();}if(this.blink>0)this.blink=Math.max(0,this.blink-dt/.17);const target=this.speaking?Math.max(this.voiceLevel,this.voiceLevel?0:.34):0;this.smoothedLevel+=(target-this.smoothedLevel)*Math.min(1,dt*12);}
    faceInside(x,y){const xx=x/.78,yy=(y+.02)/.98;return xx*xx+yy*yy<=1&&y>-.99&&y<.96;}
    draw(now){const ctx=this.ctx,w=this.width,h=this.height;if(!w||!h)return;ctx.clearRect(0,0,w,h);const scale=Math.min(w/2.05,h/2.35),cx=w/2,cy=h/2,spacing=Math.max(4.5,this.options.pointSpacing),blinkAmount=this.blink>0?Math.sin((1-this.blink)*Math.PI):0,eyeOpen=1-blinkAmount*.96,mouthOpen=this.speaking?.018+this.smoothedLevel*(.08+.045*(.5+.5*Math.sin(now/78))):.006,pulse=.82+.18*Math.sin(now/700),color=this.options.color;
      ctx.save();ctx.translate(cx,cy);ctx.scale(scale,scale);if(this.options.glow){ctx.shadowColor=color;ctx.shadowBlur=8;}
      for(let y=-.98;y<=.96;y+=spacing/scale)for(let x=-.79;x<=.79;x+=spacing/scale){if(!this.faceInside(x,y))continue;const eyeRegion=Math.abs(x)>.12&&Math.abs(x)<.55&&y>-.39&&y<-.12,mouthRegion=Math.abs(x)<.29&&y>.39&&y<.61;let yy=y;if(eyeRegion&&eyeOpen<.98)yy=-.25+(y+.25)*(.18+eyeOpen*.82);if(mouthRegion&&this.speaking)yy=.49+(y-.49)*(1+mouthOpen*3.2);const wave=Math.sin(x*13+y*9+now/850)*.12,edge=Math.max(0,1-Math.pow((x/.79)**2+((y+.02)/.99)**2,1.2));ctx.globalAlpha=Math.min(1,(.48+edge*.48+wave)*pulse);ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,yy,this.options.pointRadius*(.72+edge*.45),0,Math.PI*2);ctx.fill();}
      ctx.globalAlpha=.95;this.drawEye(ctx,-.32,-.25,eyeOpen,color);this.drawEye(ctx,.32,-.25,eyeOpen,color);this.drawCurve(ctx,t=>({x:0,y:-.10+t*.38}),18,color,.85);this.drawCurve(ctx,t=>({x:(t-.5)*.25,y:.235+.035*Math.cos((t-.5)*Math.PI)}),15,color,.9);this.drawMouth(ctx,mouthOpen,color);ctx.restore();ctx.globalAlpha=1;ctx.shadowBlur=0;ctx.restore();}
    drawEye(ctx,x,y,open,color){const width=.235,height=.105*Math.max(.06,open);this.drawCurve(ctx,t=>({x:x-width+2*width*t,y:y-height*Math.sin(Math.PI*t)}),19,color,1.35);this.drawCurve(ctx,t=>({x:x-width+2*width*t,y:y+height*.72*Math.sin(Math.PI*t)}),17,color,1.05);if(open>.2){ctx.fillStyle=color;ctx.globalAlpha=.95;ctx.beginPath();ctx.arc(x,y,.034*open,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.arc(x,y,.012*open,0,Math.PI*2);ctx.fill();}}
    drawMouth(ctx,amount,color){const half=.235,open=Math.max(.012,amount);this.drawCurve(ctx,t=>({x:(t-.5)*half*2,y:.49-.025*Math.sin(Math.PI*t)-open*Math.sin(Math.PI*t)}),21,color,1.3);this.drawCurve(ctx,t=>({x:(t-.5)*half*2,y:.49+.025*Math.sin(Math.PI*t)+open*.72*Math.sin(Math.PI*t)}),21,color,1.15);}
    drawCurve(ctx,pointAt,count,color,radius){ctx.fillStyle=color;for(let i=0;i<=count;i++){const p=pointAt(i/count);ctx.beginPath();ctx.arc(p.x,p.y,radius,0,Math.PI*2);ctx.fill();}}
  }
  return JarvisFace;
});
