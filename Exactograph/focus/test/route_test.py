"""Host-only integration test of the production tap handlers against synchronous
Android / Wear service doubles. No framework code is included in the app.
Run from the focus directory after building."""
import os
from pathlib import Path
import subprocess
pkg='io.github.u2608532108.smoothdial'
folder=Path('build/fake')
folder.mkdir(exist_ok=True)
def write(base,name,src):
    file=folder/base.replace('.','/')/(name+'.java')
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text('package '+base+';\n'+src)
a='android.app'
c='android.content'
o='android.os'
s='android.support.wearable.complications'
w='com.google.wear.services.complications'
write(o,'SystemClock','public class SystemClock {public static long now=100;public static long elapsedRealtime(){return now;}}')
write(o,'Looper','public class Looper { public static Looper getMainLooper(){return new Looper();}}')
write(o,'Handler','public class Handler {public Handler(Looper m){} public void postDelayed(Runnable r,long ms){} public void removeCallbacks(Runnable r){}}')
write(o,'Bundle','public class Bundle {}')
write(o,'OutcomeReceiver','public interface OutcomeReceiver<T,E>{void onResult(T d);void onError(E e);}')
write(c,'SharedPreferences','''import java.util.*;
public class SharedPreferences {
 final Map<String,Object> d=new HashMap<>();
 public int getInt(String k,int v){return (int)d.getOrDefault(k,v);}
 public boolean getBoolean(String k,boolean v){return (boolean)d.getOrDefault(k,v);}
 public boolean contains(String k){return d.containsKey(k);}
 public SharedPreferences edit(){return this;}
 public SharedPreferences putInt(String k,int v){d.put(k,v);return this;}
 public SharedPreferences putString(String k,String v){d.put(k,v);return this;}
 public SharedPreferences putBoolean(String k,boolean v){d.put(k,v);return this;}
 public SharedPreferences remove(String k){d.remove(k);return this;}
 public void apply(){}
}''')
write(c,'Context','''import java.util.concurrent.Executor;
public class Context {
 public static final int MODE_PRIVATE=0;
 static final SharedPreferences p=new SharedPreferences();
 public Context createDeviceProtectedStorageContext(){return this;}
 public Context getApplicationContext(){return this;}
 public SharedPreferences getSharedPreferences(String s,int n){return p;}
 public Executor getMainExecutor(){return Runnable::run;}
 public void sendBroadcast(Intent event){if(event.cls!=null)new io.github.u2608532108.smoothdial.DialProvider.Tap().onReceive(this,event);}
}''')
write(c,'ComponentName','''public class ComponentName {
 Class type;public ComponentName(Context c,Class t){type=t;}
 @Override public boolean equals(Object x){return x instanceof ComponentName && type==((ComponentName)x).type;}
}''')
write(c,'Intent','''import java.util.*;
public class Intent {
 Class cls;String action; Map<String,Object> fields=new HashMap<>();
 public Intent(Context c,Class cls){this.cls=cls;} public Intent(String s){action=s;}
 public Intent setAction(String s){action=s;return this;} public String getAction(){return action;}
 public Intent setPackage(String s){return this;} public Intent putExtra(String k,Object v){fields.put(k,v);return this;}
 public boolean hasExtra(String k){return fields.containsKey(k);}
 public int getIntExtra(String k,int def){return (int)fields.getOrDefault(k,def);}
}''')
write(c,'BroadcastReceiver','''public abstract class BroadcastReceiver {
 public abstract void onReceive(Context c,Intent i);public static int open=0;
 public static class PendingResult{public void finish(){open--;}}
 public PendingResult goAsync(){open++;return new PendingResult();}
}''')
write(a,'Activity','''public class Activity extends android.content.Context {
 public boolean closed; public void onCreate(android.os.Bundle b){}
 public void finish(){closed=true;}public void overridePendingTransition(int a,int b){}
}''')
write(a,'PendingIntent','''import android.content.*; public class PendingIntent {
 public static int FLAG_IMMUTABLE=1,FLAG_UPDATE_CURRENT=2;public Intent value;
 public static PendingIntent getBroadcast(Context c,int id,Intent tap,int f){PendingIntent p=new PendingIntent();p.value=tap;return p;}
}''')
write(s,'ComplicationProviderService','''public abstract class ComplicationProviderService extends android.content.Context {
 public abstract void onComplicationUpdate(int i,int t,ComplicationManager m);
 public void onComplicationDeactivated(int i){}
}''')
write(s,'ComplicationText','public class ComplicationText {public static String plainText(String s){return s;}}')
write(s,'ComplicationManager','''public class ComplicationManager {
 public ComplicationData last;public void noUpdateRequired(int id){}
 public void updateComplicationData(int id,ComplicationData v){last=v;}
}''')
for base in (w,s):
 write(base,'ComplicationData','''import android.app.PendingIntent;
 public class ComplicationData {
 public static final int TYPE_RANGED_VALUE=5;
 public PendingIntent action;public int mode,stamp;
 public static class Builder {
 ComplicationData d=new ComplicationData();
 public Builder(int t){}
 public Builder setMinValue(int i){return this;}public Builder setMaxValue(int i){d.stamp=i;return this;}
 public Builder setValue(int i){d.mode=i;return this;}
 public Builder setRangedMinValue(int i){return this;}public Builder setRangedMaxValue(int i){d.stamp=i;return this;}
 public Builder setRangedValue(int i){d.mode=i;return this;}
 public Builder setDataSource(Object obj){return this;}
 public Builder setContentDescription(Object obj){return this;}
 public Builder setTapAction(PendingIntent i){d.action=i;return this;}
 public ComplicationData build(){return d;}
 }
 }''')
write(w,'PlainComplicationText','public class PlainComplicationText {public PlainComplicationText(String s){}}')
write(w,'ComplicationSlotConfig','''public class ComplicationSlotConfig {
 public int getId(){return ComplicationsManager.live;}
 public android.content.ComponentName getProviderComponent(){return new android.content.ComponentName(null,io.github.u2608532108.smoothdial.DialProvider.class);}
}''')
write(w,'ActiveComplicationConfig','''public class ActiveComplicationConfig {
 public ComplicationSlotConfig getConfig(){return new ComplicationSlotConfig();}
}''')
write(w,'ComplicationsManager','''import java.util.*;import java.util.concurrent.Executor;import android.os.OutcomeReceiver;
public class ComplicationsManager {
 public static int live=101;public static ComplicationData last;public static int pushes=0;
 public void updateComplication(int id,ComplicationData d,Executor e,OutcomeReceiver<Void,Throwable> cb){
 if(id!=live){cb.onError(new Exception("old"));return;}last=d;pushes++;cb.onResult(null);}
 public void getActiveComplicationConfigsAsync(Executor e,OutcomeReceiver<List<ActiveComplicationConfig>,Throwable> cb){
 cb.onResult(Collections.singletonList(new ActiveComplicationConfig()));}
}''')
write('com.google.wear','Sdk','''public class Sdk {
 public static <T> T getWearManager(android.content.Context c,Class<T> k){return k.cast(new com.google.wear.services.complications.ComplicationsManager());}
}''')
write(pkg,'Routes','''import android.os.SystemClock;import android.content.*;
import com.google.wear.services.complications.ComplicationsManager;
import android.support.wearable.complications.ComplicationManager;
public class Routes {
 static void check(boolean v){if(!v)throw new AssertionError();}
 public static void main(String[]args) {
 DialProvider d=new DialProvider(); SharedPreferences p=DialProvider.state(d);
 ComplicationManager legacy=new ComplicationManager();d.onComplicationUpdate(101,5,legacy);
 check(legacy.last.action==null && legacy.last.mode==0);
 HubProvider center=new HubProvider(); ComplicationManager button=new ComplicationManager();
 center.onComplicationUpdate(202,5,button);
 check(button.last.action!=null && !button.last.action.value.hasExtra("instance"));
 check(p.getInt("instance",0)==101);
 d.sendBroadcast(new Intent(d,DialProvider.Tap.class).setAction("cycle").putExtra("instance",101));
 check(p.getInt("taps",0)==0);
 p.edit().remove("instance").apply();
 for(int i=1;i<=1002;i++){
  SystemClock.now+=85; if(i==31)ComplicationsManager.live=985;
  d.sendBroadcast(button.last.action.value);
  check(ComplicationsManager.last.mode==i%3 && ComplicationsManager.last.action==null);
  check(p.getInt("instance",0)==ComplicationsManager.live);
  check(ComplicationsManager.last.stamp>=10000 && ComplicationsManager.last.stamp<7000000);
 }
 check(ComplicationsManager.pushes==1002 && p.getInt("taps",0)==1002);
 DialProvider.sync(d);
 check(ComplicationsManager.last.action==null && ComplicationsManager.last.mode==0);
 d.onComplicationDeactivated(985);
 check(!p.contains("instance"));
 d.onComplicationUpdate(990,5,legacy);
 check(legacy.last.action==null && p.getInt("instance",0)==990);
 check(BroadcastReceiver.open==0);
 for(int i=1;i<=6;i++){
  SystemClock.now+=1200;
  d.sendBroadcast(button.last.action.value);
  check(ComplicationsManager.last.mode==i%3);
  check((ComplicationsManager.last.stamp>=7000000)==(i>1 && i%3!=0));
 }
 check(BroadcastReceiver.open==0);
 java.util.Calendar clock=java.util.Calendar.getInstance(java.util.TimeZone.getTimeZone("UTC"));
 clock.set(2026,11,19,23,59,59);clock.set(java.util.Calendar.MILLISECOND,999);
 check(DialProvider.encode(clock,false)==6057999);
 clock.add(java.util.Calendar.MILLISECOND,1);
 check(DialProvider.encode(clock,true)==7010000);
 System.out.println("PASS 1002 rapid hub taps, six normal taps including a stale ID, ID recovery, rebind, week rollover");
 }
}''')
classes=folder/'classes'
subprocess.run(['java','-jar',str(Path(os.environ.get('DIAL_SDK','/tmp/sdk'))/'ecj.jar'),'-8','-nowarn','-proc:none','-d',str(classes),*map(str,folder.rglob('*.java')),*['src/'+x+'.java' for x in ('HubProvider','DialProvider','ModePump','WearUpdate')]],check=True)
subprocess.run(['java','-cp',str(classes),pkg+'.Routes'],check=True)
