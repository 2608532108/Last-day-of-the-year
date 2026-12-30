package io.github.u2608532108.smoothdial;

import android.content.ComponentName;
import android.content.Context;
import android.os.OutcomeReceiver;
import android.os.SystemClock;
import com.google.wear.services.complications.ActiveComplicationConfig;
import com.google.wear.services.complications.ComplicationSlotConfig;
import java.util.List;
import com.google.wear.Sdk;
import com.google.wear.services.complications.ComplicationData;
import com.google.wear.services.complications.ComplicationsManager;
import com.google.wear.services.complications.PlainComplicationText;

/** Isolate optional wear-sdk classes from the service's initial bind. */
final class WearUpdate {
    static void send(Context c,int instance,int mode,ModePump.Reply reply){
        ComplicationsManager api=Sdk.getWearManager(c,ComplicationsManager.class);
        if(api==null){reply.complete(false);return;}
        new Delivery(c,api,mode,reply).sendOrFind(instance);
    }
    static ComplicationData data(Context c,int instance,int mode){
        ComplicationData.Builder item=new ComplicationData.Builder(
                android.support.wearable.complications.ComplicationData.TYPE_RANGED_VALUE)
            .setRangedMinValue(0).setRangedMaxValue(DialProvider.stamp(instance,mode)).setRangedValue(mode)
            .setContentDescription(new PlainComplicationText("刻度显示"))
            .setDataSource(new ComponentName(c,DialProvider.class));
        return item.build();
    }
    // Updates and re-selecting a watch face can invalidate its old instance ID.
    // Resolve the system ID, never substitute the local XML slot number for it.
    private static final class Delivery {
        final Context c;
        final ComplicationsManager api;
        final int mode;
        final ModePump.Reply reply;
        final long until=SystemClock.elapsedRealtime()+1150;
        Delivery(Context c,ComplicationsManager api,int mode,ModePump.Reply reply){
            this.c=c;this.api=api;this.mode=mode;this.reply=reply;
        }
        void sendOrFind(int id){
            if(id==DialProvider.LOOK_UP)find(id);
            else deliver(id,true);
        }
        void find(int previous){
            if(SystemClock.elapsedRealtime()>=until){reply.complete(false);return;}
            try{
                api.getActiveComplicationConfigsAsync(c.getMainExecutor(),
                    new OutcomeReceiver<List<ActiveComplicationConfig>,Throwable>(){
                    public void onResult(List<ActiveComplicationConfig> list){
                        if(SystemClock.elapsedRealtime()>=until)return;
                        try {
                            ComponentName own=new ComponentName(c,DialProvider.class);
                            for(ActiveComplicationConfig entry:list){
                                ComplicationSlotConfig slot=entry.getConfig();
                                if(own.equals(slot.getProviderComponent()) && slot.getId()!=previous){
                                    deliver(slot.getId(),false);
                                    return;
                                }
                            }
                        } catch(RuntimeException | LinkageError ignored){}
                        reply.complete(false);
                    }
                    public void onError(Throwable e){reply.complete(false);}
                });
            } catch(RuntimeException | LinkageError e){reply.complete(false);}
        }
        void deliver(int id,boolean recover){
            try{
                api.updateComplication(id,data(c,id,mode),c.getMainExecutor(),new OutcomeReceiver<Void,Throwable>(){
                    public void onResult(Void unused){
                        if(SystemClock.elapsedRealtime()<until){
                            DialProvider.accepted(id,mode);
                            android.content.SharedPreferences prefs=DialProvider.state(c);
                            if(prefs.getInt("instance",DialProvider.LOOK_UP)!=id)
                                prefs.edit().putInt("instance",id).apply();
                            reply.complete(true);
                        }
                    }
                    public void onError(Throwable e){
                        if(recover)find(id);else reply.complete(false);
                    }
                });
            } catch(RuntimeException | LinkageError e){
                if(recover)find(id);else reply.complete(false);
            }
        }
    }
}
