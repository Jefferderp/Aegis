package com.beemdevelopment.aegis.ui;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.Intent;

import androidx.biometric.BiometricPrompt;
import androidx.preference.PreferenceManager;
import androidx.test.core.app.ApplicationProvider;

import com.beemdevelopment.aegis.R;
import com.beemdevelopment.aegis.vault.VaultRepository;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.util.ReflectionHelpers;

import java.io.InputStream;
import java.io.OutputStream;

import javax.crypto.spec.SecretKeySpec;

@RunWith(RobolectricTestRunner.class)
public class AuthActivityTest {
    // Observe prompt requests without requiring Android Keystore hardware.
    public static class Probe extends AuthActivity {
        int prompts;

        @Override
        public BiometricPrompt showBiometricPrompt() {
            prompts++;
            return null;
        }
    }

    private ActivityController<Probe> launch(boolean manualLock, boolean keyAvailable) throws Exception {
        Context context = ApplicationProvider.getApplicationContext();
        try (InputStream in = getClass().getResourceAsStream("/com/beemdevelopment/aegis/importers/aegis_encrypted.json");
             OutputStream out = context.openFileOutput(VaultRepository.FILENAME, Context.MODE_PRIVATE)) {
            in.transferTo(out);
        }
        PreferenceManager.getDefaultSharedPreferences(context).edit()
                .putBoolean("pref_password_reminder", true)
                .putLong("pref_password_reminder_counter", 1L).apply();
        Intent intent = new Intent(context, Probe.class).putExtra("inhibitBioPrompt", manualLock);
        ActivityController<Probe> controller = Robolectric.buildActivity(Probe.class, intent).create();
        if (keyAvailable) {
            ReflectionHelpers.setField(controller.get(), "_bioKey", new SecretKeySpec(new byte[32], "AES"));
        }
        return controller.start().resume();
    }

    @Test
    public void overdueLegacyReminderDoesNotBlockPrompt() throws Exception {
        try (ActivityController<Probe> controller = launch(false, true)) {
            assertEquals(1, controller.get().prompts);
        }
    }

    @Test
    public void manualLockWaitsUntilNextOpen() throws Exception {
        try (ActivityController<Probe> controller = launch(true, true)) {
            assertEquals(0, controller.get().prompts);
            controller.pause().resume();
            assertEquals(1, controller.get().prompts);
        }
    }

    @Test
    public void missingKeyFocusesPassword() throws Exception {
        try (ActivityController<Probe> controller = launch(false, false)) {
            assertEquals(0, controller.get().prompts);
            assertTrue(controller.get().findViewById(R.id.text_password).hasFocus());
        }
    }
}
