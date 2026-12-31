// SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
// SPDX-License-Identifier: Apache-2.0

package hc;

import android.content.Context;
import android.location.GnssStatus;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

/**
 * Standalone GNSS probe run via app_process as uid 2000 (adb shell, not root):
 *   CLASSPATH=/data/local/tmp/gpsprobe.dex app_process /system/bin hc.GpsProbe
 * It requests GPS updates for 45 s and logs to logcat tag GpsProbe.
 * Uses com.android.shell's Context so LocationManager CallerIdentity accepts the package.
 */
public class GpsProbe {
    static final String TAG = "GpsProbe";
    static int lastSvs = -1;

    public static void main(String[] args) throws Exception {
        Looper.prepareMainLooper();
        Class<?> at = Class.forName("android.app.ActivityThread");
        Object thread = at.getDeclaredMethod("systemMain").invoke(null);
        Context ctx = (Context) at.getMethod("getSystemContext").invoke(thread);
        final Context shellCtx = ctx.createPackageContext("com.android.shell", 0);
        final LocationManager lm = (LocationManager) shellCtx.getSystemService(Context.LOCATION_SERVICE);
        Log.i(TAG, "provider enabled=" + lm.isProviderEnabled(LocationManager.GPS_PROVIDER));
        try {
            lm.registerGnssStatusCallback(new GnssStatus.Callback() {
                @Override
                public void onStarted() { Log.i(TAG, "gnss onStarted"); }
                @Override
                public void onStopped() { Log.i(TAG, "gnss onStopped"); }
                @Override
                public void onFirstFix(int ttffMillis) { Log.i(TAG, "gnss onFirstFix ttff=" + ttffMillis); }
                @Override
                public void onSatelliteStatusChanged(GnssStatus status) {
                    int n = status.getSatelliteCount();
                    int used = 0, best = -127;
                    StringBuilder sb = new StringBuilder();
                    for (int i = 0; i < n; i++) {
                        if (status.usedInFix(i)) used++;
                        float snr = status.getCn0DbHz(i);
                        if (snr > best) best = (int) snr;
                        sb.append(status.getConstellationType(i)).append(':')
                          .append(status.getSvid(i)).append(':')
                          .append((int) snr).append(status.usedInFix(i) ? "*" : "").append(' ');
                    }
                    if (n != lastSvs || n > 0) {
                        lastSvs = n;
                        Log.i(TAG, "sv count=" + n + " used=" + used + " bestCn0=" + best + " " + sb);
                    }
                }
            }, new Handler(Looper.getMainLooper()));
        } catch (Throwable t) {
            Log.e(TAG, "registerGnssStatusCallback failed", t);
        }
        Location last = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER);
        Log.i(TAG, "lastKnown=" + last);
        lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000, 0, new LocationListener() {
            @Override public void onLocationChanged(Location l) {
                Log.i(TAG, "LOCATION " + l.getLatitude() + "," + l.getLongitude()
                        + " acc=" + l.getAccuracy() + " time=" + l.getTime()
                        + " provider=" + l.getProvider());
            }
            @Override public void onStatusChanged(String p, int s, Bundle b) {
                Log.i(TAG, "status " + p + " " + s);
            }
            @Override public void onProviderEnabled(String p) { Log.i(TAG, "enabled " + p); }
            @Override public void onProviderDisabled(String p) { Log.i(TAG, "disabled " + p); }
        }, Looper.getMainLooper());
        Log.i(TAG, "requestLocationUpdates sent");
        Handler h = new Handler(Looper.getMainLooper());
        h.postDelayed(new Runnable() {
            @Override public void run() {
                Log.i(TAG, "probe timeout, exiting");
                System.exit(0);
            }
        }, 45000);
        Looper.loop();
    }
}
