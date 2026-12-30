package io.github.u2608532108.turbodial;

import android.os.*;
import java.io.*;
import com.google.wear.Sdk;
import com.google.wear.services.watchfaces.watchfacepush.*;

/** Register only this package's dial. Never replace a different watch face. */
final class Push {
    static void register(Main a) {
        WatchFacePushManager api=Sdk.getWearManager(a,WatchFacePushManager.class);
        if(api==null){a.show("系统未提供 Watch Face Push");return;}
        api.listWatchFaceSlots(a.getMainExecutor(),new OutcomeReceiver<ListWatchFaceSlotsResponse,WatchFacePushManager.ListException>(){
            public void onResult(ListWatchFaceSlotsResponse r){
                String pkg=a.getPackageName()+".watchfacepush.dial";
                for(WatchFaceSlot s:r.getInstalledWatchFaceSlots()){
                    if(!pkg.equals(s.getPackageName()))continue;
                    if(s.getVersionCode()>=22){ready(a);return;}
                    install(a,api,s.getSlotId());return;
                }
                if(r.getAvailableSlotCount()<=0){a.show("没有可用表盘槽位");return;}
                install(a,api,null);
            }
            public void onError(WatchFacePushManager.ListException e){a.show("读取表盘失败 "+e.getErrorCode());}
        });
    }
    static void ready(Main a) {
        a.show("已注册，请在表盘列表选择\n「精准时图 · 极速」");
        DialProvider.sync(a);
        a.info();
    }
    static void close(ParcelFileDescriptor fd){try{fd.close();}catch(IOException ignored){}}
    static void install(Main a,WatchFacePushManager api,String slot){
        File f=new File(a.getCacheDir(),"dial.apk");
        try(InputStream in=a.getAssets().open("default_watchface.apk");FileOutputStream out=new FileOutputStream(f)){
            byte[] buf=new byte[16384];
            for(int n;(n=in.read(buf))!=-1;)out.write(buf,0,n);
        }catch(IOException e){a.show("无法读取表盘资源");return;}
        final ParcelFileDescriptor fd;
        try{fd=ParcelFileDescriptor.open(f,ParcelFileDescriptor.MODE_READ_ONLY);}
        catch(IOException e){a.show("无法打开表盘资源");return;}
        try{
            String token=a.getString(R.string.default_wf_token);
            if(slot==null)api.addWatchFace(fd,token,a.getMainExecutor(),new OutcomeReceiver<WatchFaceSlot,WatchFacePushManager.AddException>(){
                public void onResult(WatchFaceSlot s){close(fd);ready(a);}
                public void onError(WatchFacePushManager.AddException e){close(fd);a.show("注册表盘失败 "+e.getErrorCode());}
            });
            else api.updateWatchFace(slot,fd,token,a.getMainExecutor(),new OutcomeReceiver<WatchFaceSlot,WatchFacePushManager.UpdateException>(){
                public void onResult(WatchFaceSlot s){close(fd);ready(a);}
                public void onError(WatchFacePushManager.UpdateException e){close(fd);a.show("更新表盘失败 "+e.getErrorCode());}
            });
        }catch(RuntimeException | LinkageError e){close(fd);a.missing(e);}
    }
}
