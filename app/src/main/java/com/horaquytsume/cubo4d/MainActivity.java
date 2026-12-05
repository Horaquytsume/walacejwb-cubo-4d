package com.horaquytsume.cubo4d;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.*;
import android.view.*;
import android.widget.*;
import android.graphics.drawable.GradientDrawable;
import android.graphics.Typeface;

public class MainActivity extends Activity {
  private CubeView cube;
  private TextView play;
  @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().setStatusBarColor(Color.rgb(8,12,25));getWindow().setNavigationBarColor(Color.rgb(8,12,25));build();}
  private int dp(float n){return (int)(n*getResources().getDisplayMetrics().density+.5f);}
  private GradientDrawable bg(int color,int stroke){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(18));if(stroke!=0)d.setStroke(dp(1),stroke);return d;}
  private TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextColor(color);t.setTextSize(size);t.setGravity(Gravity.CENTER_VERTICAL);if(bold)t.setTypeface(Typeface.create("sans-serif",Typeface.BOLD));return t;}
  private TextView button(String s,int fill,int stroke){TextView t=text(s,14,Color.WHITE,true);t.setGravity(Gravity.CENTER);t.setPadding(dp(8),dp(12),dp(8),dp(12));t.setBackground(bg(fill,stroke));t.setClickable(true);t.setFocusable(true);return t;}
  private void build(){
    LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(20),dp(18),dp(20),dp(12));root.setBackgroundColor(Color.rgb(8,12,25));setContentView(root);
    TextView eyebrow=text("GEOMETRIA • PROJEÇÃO 4D",11,Color.rgb(113,205,255),true);root.addView(eyebrow,new LinearLayout.LayoutParams(-1,dp(22)));
    LinearLayout titleRow=new LinearLayout(this);titleRow.setGravity(Gravity.CENTER_VERTICAL);TextView title=text("Hipercubo 4D",27,Color.WHITE,true);titleRow.addView(title,new LinearLayout.LayoutParams(0,dp(42),1));TextView live=text("●  AO VIVO",10,Color.rgb(121,244,196),true);live.setPadding(dp(10),dp(7),dp(10),dp(7));live.setBackground(bg(0xff132b31,0xff24535a));titleRow.addView(live);root.addView(titleRow);
    TextView sub=text("Um tesseract em movimento — gire com o toque",13,0xff9daecb,false);root.addView(sub,new LinearLayout.LayoutParams(-1,dp(27)));
    cube=new CubeView();root.addView(cube,new LinearLayout.LayoutParams(-1,0,1));
    LinearLayout axis=new LinearLayout(this);axis.setGravity(Gravity.CENTER_VERTICAL);TextView axisTitle=text("PLANOS DE ROTAÇÃO",10,0xff8293b4,true);axis.addView(axisTitle,new LinearLayout.LayoutParams(0,dp(30),1));root.addView(axis);
    LinearLayout axes=new LinearLayout(this);axes.setOrientation(LinearLayout.HORIZONTAL);String[] names={"XW","YW","ZW"};for(int i=0;i<3;i++){final int k=i;TextView a=button(names[i]+"  ✓",0xff18213a,0xff384668);a.setTextColor(new int[]{0xff76d7ff,0xffffa86b,0xffd99cff}[i]);a.setOnClickListener(v->{cube.axes[k]=!cube.axes[k];a.setText(names[k]+(cube.axes[k]?"  ✓":"  ○"));cube.invalidate();});LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(43),1);if(i>0)p.leftMargin=dp(8);axes.addView(a,p);}root.addView(axes,new LinearLayout.LayoutParams(-1,dp(43)));
    LinearLayout actions=new LinearLayout(this);actions.setPadding(0,dp(10),0,0);play=button("Ⅱ  Pausar",0xff7060ff,0);play.setOnClickListener(v->{cube.playing=!cube.playing;play.setText(cube.playing?"Ⅱ  Pausar":"▶  Continuar");if(cube.playing)cube.invalidate();});actions.addView(play,new LinearLayout.LayoutParams(0,dp(48),1));TextView reset=button("↺  Centro",0xff151e34,0xff2a3858);LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(0,dp(48),1);rp.leftMargin=dp(7);actions.addView(reset,rp);reset.setOnClickListener(v->{cube.reset();});TextView tag=button("Aa  Rótulos",0xff151e34,0xff2a3858);LinearLayout.LayoutParams tp=new LinearLayout.LayoutParams(0,dp(48),1);tp.leftMargin=dp(7);actions.addView(tag,tp);tag.setOnClickListener(v->{cube.showLabels=!cube.showLabels;tag.setText(cube.showLabels?"Aa  Ocultar":"Aa  Rótulos");cube.invalidate();});root.addView(actions);
    TextView hint=text("ARRASTE para girar  ·  PINÇA para zoom  ·  TOQUE DUPLO para reiniciar",10,0xff7989a8,false);hint.setGravity(Gravity.CENTER);hint.setPadding(0,dp(8),0,0);root.addView(hint,new LinearLayout.LayoutParams(-1,dp(26)));
  }
  private class CubeView extends View {
    final Paint p=new Paint(3);final float[][] base=new float[16][4];boolean[] axes={true,true,true};boolean playing=true,showLabels=false;float ax=.38f,ay=-.45f,zoom=1f;float downX,downY,pinch0;long lastTap=0;boolean moved=false;
    CubeView(){super(MainActivity.this);for(int i=0;i<16;i++)for(int j=0;j<4;j++)base[i][j]=((i>>j)&1)==0?-1:1;setLayerType(View.LAYER_TYPE_SOFTWARE,null);}
    void reset(){ax=.38f;ay=-.45f;zoom=1;invalidate();}
    @Override protected void onDraw(Canvas c){super.onDraw(c);float w=getWidth(),h=getHeight();if(w<=0||h<=0)return;if(playing)postInvalidateDelayed(16);
      c.drawColor(0xff0a1022);p.setShader(new RadialGradient(w*.5f,h*.48f,Math.max(w,h)*.62f,new int[]{0xff14294a,0xff101a32,0xff0a1022},null,Shader.TileMode.CLAMP));c.drawRect(0,0,w,h,p);p.setShader(null);
      for(int i=0;i<46;i++){float sx=((i*73+19)%997)/997f*w,sy=((i*137+41)%991)/991f*h;p.setColor(i%5==0?0x8affd9a3:0x4d97c9ff);p.setAlpha(70+(i%4)*35);c.drawCircle(sx,sy,i%7==0?1.6f:.8f,p);}p.setAlpha(255);
      float cx=w*.5f,cy=h*.49f,scale=Math.min(w,h)*.255f*zoom;float[][] pts=new float[16][3];float t=System.nanoTime()/1e9f;
      for(int i=0;i<16;i++){double[] q={base[i][0],base[i][1],base[i][2],base[i][3]};if(playing){if(axes[0])rot(q,0,3,t*.48);if(axes[1])rot(q,1,3,t*.34);if(axes[2])rot(q,2,3,t*.27);}double d4=3.5-q[3],xx=q[0]*3.5/d4,yy=q[1]*3.5/d4,zz=q[2]*3.5/d4;double cyaw=Math.cos(ay),syaw=Math.sin(ay),cp=Math.cos(ax),sp=Math.sin(ax);double x=xx*cyaw-zz*syaw,z=xx*syaw+zz*cyaw,y=yy*cp-z*sp;z=yy*sp+z*cp;double fac=4.5/(4.5-z);pts[i][0]=(float)(cx+x*scale*fac);pts[i][1]=(float)(cy+y*scale*fac);pts[i][2]=(float)z;}
      p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1);p.setColor(0x203f75a7);c.drawCircle(cx,cy,scale*1.62f,p);c.drawCircle(cx,cy,scale*1.18f,p);c.drawLine(cx-scale*1.7f,cy,cx+scale*1.7f,cy,p);c.drawLine(cx,cy-scale*1.7f,cx,cy+scale*1.7f,p);
      int[] cols={0xff53d9ff,0xffffa45f,0xffb999ff,0xff77f0c2};for(int i=0;i<16;i++)for(int bit=0;bit<4;bit++){int j=i^(1<<bit);if(j<=i)continue;float depth=(pts[i][2]+pts[j][2])*.5f;p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeWidth(bit==3?2.4f:1.55f);p.setColor(cols[bit]);p.setAlpha((int)(125+Math.max(0,Math.min(1,(depth+2)/4))*105));c.drawLine(pts[i][0],pts[i][1],pts[j][0],pts[j][1],p);}
      for(int i=0;i<16;i++){float x=pts[i][0],y=pts[i][1];int col=(i&8)!=0?0xffffbd76:0xff80e5ff;p.setStyle(Paint.Style.FILL);p.setColor(col);p.setAlpha(45);c.drawCircle(x,y,10,p);p.setAlpha(255);p.setColor(col);c.drawCircle(x,y,3.5f,p);p.setColor(Color.WHITE);c.drawCircle(x,y,1.15f,p);if(showLabels){p.setTextSize(10);p.setTypeface(Typeface.create("sans-serif-medium",0));p.setColor(0xffd7e5ff);c.drawText(Integer.toBinaryString(16|i).substring(1),x+7,y-6,p);}}
      p.setStyle(Paint.Style.FILL);p.setTextSize(dp(11));p.setTypeface(Typeface.create("sans-serif-medium",0));p.setColor(0xff9eafcc);c.drawText("16 VÉRTICES  ·  32 ARESTAS",dp(14),h-dp(17),p);p.setTextAlign(Paint.Align.RIGHT);p.setColor(0xff6e7fa1);c.drawText("4D → 3D → 2D",w-dp(14),h-dp(17),p);p.setTextAlign(Paint.Align.LEFT);
    }
    void rot(double[]q,int a,int b,double t){double co=Math.cos(t),si=Math.sin(t),x=q[a],y=q[b];q[a]=x*co-y*si;q[b]=x*si+y*co;}
    @Override public boolean onTouchEvent(MotionEvent e){if(e.getPointerCount()==2){float dx=e.getX(0)-e.getX(1),dy=e.getY(0)-e.getY(1),dist=(float)Math.sqrt(dx*dx+dy*dy);if(e.getActionMasked()==MotionEvent.ACTION_POINTER_DOWN)pinch0=dist;else if(e.getActionMasked()==MotionEvent.ACTION_MOVE&&pinch0>0){zoom=Math.max(.55f,Math.min(1.8f,zoom*dist/pinch0));pinch0=dist;invalidate();}return true;}switch(e.getAction()){case MotionEvent.ACTION_DOWN:downX=e.getX();downY=e.getY();moved=false;return true;case MotionEvent.ACTION_MOVE:float dx=e.getX()-downX,dy=e.getY()-downY;if(Math.abs(dx)+Math.abs(dy)>5)moved=true;ay+=dx*.009f;ax+=dy*.009f;downX=e.getX();downY=e.getY();invalidate();return true;case MotionEvent.ACTION_UP:if(!moved){long now=e.getEventTime();if(now-lastTap<320)reset();lastTap=now;}performClick();return true;}return true;}
    @Override public boolean performClick(){super.performClick();return true;}
  }
}
