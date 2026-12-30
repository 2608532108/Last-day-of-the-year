package io.github.u2608532108.smoothdial;
import android.support.wearable.complications.*;

/** Only the hub returns an action. Its system instance never receives scale data. */
@SuppressWarnings("deprecation")
public final class HubProvider extends ComplicationProviderService {
    @Override public void onComplicationUpdate(int id,int type,ComplicationManager manager) {
        if(type!=ComplicationData.TYPE_RANGED_VALUE){manager.noUpdateRequired(id);return;}
        manager.updateComplicationData(id,new ComplicationData.Builder(type)
            .setMinValue(0).setMaxValue(2).setValue(1)
            .setContentDescription(ComplicationText.plainText("轻点切换刻度"))
            .setTapAction(DialProvider.action(this,id)).build());
    }
}
