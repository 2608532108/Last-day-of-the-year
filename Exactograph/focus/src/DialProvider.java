package io.github.u2608532108.smoothdial;

import android.app.PendingIntent;
import android.content.*;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.support.wearable.complications.*;

@SuppressWarnings("deprecation")
public final class DialProvider extends ComplicationProviderService {
    static final int LOOK_UP=Integer.MIN_VALUE;
    static SharedPreferences state(Context c) {
        return c.createDeviceProtectedStorageContext().getSharedPreferences("dial", Context.MODE_PRIVATE);
    }
    // A confirmed, settled neighbour permits two exact shortcuts. Never
    // infer a previous state from taps that the OS may have coalesced.
    private static int lastId=LOOK_UP, lastMode=-1;
    private static long lastAck;
    static void accepted(int id,int mode) {
        lastId=id; lastMode=mode; lastAck=SystemClock.elapsedRealtime();
    }
    static int stamp(int id,int mode) {
        boolean adjacent=id==lastId && mode>0 && lastMode+1==mode &&
            SystemClock.elapsedRealtime()-lastAck>=1100;
        lastMode=-1;
        return encode(java.util.Calendar.getInstance(),adjacent);
    }
    static int encode(java.util.Calendar c,boolean adjacent) {
        int seconds=(((c.get(java.util.Calendar.DAY_OF_WEEK)-1)*24
            +c.get(java.util.Calendar.HOUR_OF_DAY))*60+c.get(java.util.Calendar.MINUTE))*60
            +c.get(java.util.Calendar.SECOND);
        // All values fit exactly in the provider float (integers below 2^24).
        return 10000+seconds*10+c.get(java.util.Calendar.MILLISECOND)/100
            +(adjacent?7000000:0);
    }
    static void sync(Context c) {
        c.sendBroadcast(new Intent(c,Tap.class).setAction("sync"));
    }
    static PendingIntent action(Context c,int id) {
        Intent tap=new Intent(c,Tap.class).setAction("hub");
        return PendingIntent.getBroadcast(c,id,tap,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    @Override public void onComplicationUpdate(int id,int type,ComplicationManager manager) {
        if(type!=ComplicationData.TYPE_RANGED_VALUE){manager.noUpdateRequired(id);return;}
        SharedPreferences p=state(this);
        int mode=p.getInt("mode",0);
        ComplicationData.Builder item=new ComplicationData.Builder(type).setMinValue(0).setMaxValue(stamp(id,mode))
            .setValue(mode)
            .setContentDescription(ComplicationText.plainText("刻度显示"));
        manager.updateComplicationData(id,item.build());
        accepted(id,mode);
        Tap.retryAfter=0;
        p.edit().putInt("instance",id).putInt("requests",p.getInt("requests",0)+1)
            .putInt("sent",mode).putString("route","系统请求").apply();
    }
    @Override public void onComplicationDeactivated(int id) {
        if(lastId==id) lastMode=-1;
        SharedPreferences p=state(this);
        if(p.contains("instance") && p.getInt("instance",0)==id)p.edit().remove("instance").apply();
    }
    // Compatibility path when the device lacks direct complication updates.
    static void refresh(Context c) {
        PendingIntent identity=PendingIntent.getBroadcast(c,0,new Intent(c,Tap.class)
                .setAction("identity"),PendingIntent.FLAG_IMMUTABLE);
        String prefix="android.support.wearable.complications.";
        c.sendBroadcast(new Intent(prefix+"ACTION_REQUEST_UPDATE_ALL")
            .setPackage("com.google.android.wearable.app")
            .putExtra(prefix+"EXTRA_PROVIDER_COMPONENT",new ComponentName(c,DialProvider.class))
            .putExtra(prefix+"EXTRA_PENDING_INTENT",identity));
    }
    public static final class Tap extends BroadcastReceiver {
        private static ModePump pump;
        private static long retryAfter;

        private static final Handler main=new Handler(Looper.getMainLooper());
        @Override public void onReceive(Context receiver,Intent event) {
            String source=event.getAction();
            boolean sync="sync".equals(source);
            boolean tapped="hub".equals(source);
            if(!sync && !tapped)return;
            Context c=receiver.getApplicationContext();
            SharedPreferences p=state(c);

            int previous=p.getInt("mode",0);
            int mode=sync?previous:ModePump.next(previous);
            int id=p.getInt("instance",LOOK_UP);
            if(tapped)p.edit().putInt("mode",mode).putInt("taps",p.getInt("taps",0)+1).apply();
            if(pump==null) pump=new ModePump((instance,target,reply)->{
                if(instance!=LOOK_UP && SystemClock.elapsedRealtime()<retryAfter){reply.complete(false);return;}
                Runnable timeout=()->reply.complete(false);
                main.postDelayed(timeout,1200);
                WearUpdate.send(c,instance,target,ok->{
                    main.removeCallbacks(timeout);
                    reply.complete(ok);
                });
            });
            PendingResult pending=goAsync();
            pump.submit(id,mode,result->{
                try {
                    if(result==ModePump.Result.SUPERSEDED)return;
                    if(result==ModePump.Result.SENT) {
                        p.edit().putInt("sent",mode).putString("route","系统已接收").apply();
                    } else {
                        long now=SystemClock.elapsedRealtime();
                        if(id!=LOOK_UP && now>=retryAfter)retryAfter=now+2000;
                        if(id==p.getInt("instance",LOOK_UP))p.edit().remove("instance").apply();
                        p.edit().putString("route","等待刷新").apply();
                        refresh(c);
                    }
                } catch(RuntimeException e) {
                    p.edit().putString("route","刷新受限").apply();
                } finally {pending.finish();}
            });
        }
    }
}
