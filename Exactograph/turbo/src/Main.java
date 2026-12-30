package io.github.u2608532108.turbodial;

import android.app.Activity;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.*;
import android.content.SharedPreferences;

public final class Main extends Activity {
    private TextView status,counts;
    private LinearLayout root;
    private Button retry;
    private boolean checking;
    private final Runnable timeout=()->{if(checking)show("系统未响应，请检查表盘列表");};
    void show(String s){
        checking=false;
        status.removeCallbacks(timeout);
        status.setText(s);
        retry.setEnabled(true);
    }
    void check(){
        if(checking)return;
        checking=true;
        retry.setEnabled(false);
        status.setText("正在检查表盘…");
        status.postDelayed(timeout,10000);
        String direct=getPackageName()+".direct";
        if(getPackageManager().checkSignatures(getPackageName(),direct)==PackageManager.SIGNATURE_MATCH){
            try {
                long current=getPackageManager().getPackageInfo(direct,0).getLongVersionCode();
                if(current<22)show("直装表盘仍为旧版\n请覆盖安装 0.12.0 直装包");
                else show("已安装直装表盘 0.12.0\n「精准时图 · 极速直装」");
                return;
            } catch(PackageManager.NameNotFoundException ignored) {
                // The direct package may have just been removed.
            }
        }
        try{Push.register(this);}
        catch(LinkageError | RuntimeException e){missing(e);}
    }
    void missing(Throwable e){show("系统注册不可用\n"+e.getClass().getSimpleName());}
    TextView text(int size,int color){
        TextView v=new TextView(this);
        v.setGravity(Gravity.CENTER);v.setTextSize(size);v.setTextColor(color);
        root.addView(v,new LinearLayout.LayoutParams(-1,-2));
        return v;
    }
    void info(){
        SharedPreferences p=DialProvider.state(this);
        int sent=p.getInt("sent",-1);
        String[] names={"收回","秒盘","双盘"};
        counts.setText("点按 "+p.getInt("taps",0)+" 次 · 请求 "+p.getInt("requests",0)+" 次\n"
            +p.getString("route","等待绑定")+(sent<0?"":" · "+names[sent]));
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);
        root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);root.setGravity(Gravity.CENTER);
        int pad=getResources().getDisplayMetrics().widthPixels/7;
        root.setPadding(pad,pad*2/3,pad,pad*2/3);
        text(14,0xff68dfc7).setText("精准时图 · 极速 0.12.0");
        status=text(12,0xfff4f6ff);
        counts=text(11,0xffb2b8d2);
        retry=new Button(this);
        retry.setText("重新检查");retry.setTextSize(13);retry.setTextColor(0xff88caff);
        retry.setOnClickListener(v->{info();check();});
        root.addView(retry,new LinearLayout.LayoutParams(-1,-2));
        scroll.addView(root);setContentView(scroll);info();check();
    }
    @Override public void onResume(){super.onResume();info();}
    @Override public void onDestroy(){status.removeCallbacks(timeout);super.onDestroy();}
}
