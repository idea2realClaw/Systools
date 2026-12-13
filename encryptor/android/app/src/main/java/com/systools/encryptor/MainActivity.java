package com.systools.encryptor;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.Locale;

/**
 * 我的密码箱 - local encrypt/decrypt with a shared passphrase.
 * Byte-for-byte interoperable with the web version (CryptoJS AES OpenSSL format).
 */
public class MainActivity extends Activity {

    private EditText keyInput;
    private EditText plainInput;
    private EditText cipherInput;
    private TextView plainResult;
    private TextView cipherResult;
    private LinearLayout plainResultBox;
    private LinearLayout cipherResultBox;
    private TextView plainError;
    private TextView cipherError;
    private TextView tabEncrypt;
    private TextView tabDecrypt;
    private LinearLayout encryptPanel;
    private LinearLayout decryptPanel;

    private static final int GOLD = Color.rgb(176, 122, 74);
    private static final int GOLD_DARK = Color.rgb(138, 90, 46);
    private static final int TEXT_WHITE = Color.WHITE;
    private static final int TEXT_DIM = Color.argb(102, 255, 255, 255);
    private static final int TEXT_DIMMER = Color.argb(89, 255, 255, 255);
    private static final int GREEN = Color.rgb(168, 255, 120);
    private static final int ERROR_RED = Color.rgb(199, 91, 63);
    private static final int FIELD_BG = Color.argb(18, 255, 255, 255);

    private static final String PREFS = "encryptor_prefs";
    private static final String PREFS_LANG = "lang"; // "system" | "zh" | "en"

    /** Apply saved language preference before UI is built. */
    private void applyLocale() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        String lang = sp.getString(PREFS_LANG, "system");
        Locale locale;
        if ("zh".equals(lang)) {
            locale = Locale.SIMPLIFIED_CHINESE;
        } else if ("en".equals(lang)) {
            locale = Locale.ENGLISH;
        } else {
            locale = Locale.getDefault();
        }
        Configuration cfg = new Configuration(getResources().getConfiguration());
        cfg.setLocale(locale);
        getResources().updateConfiguration(cfg, getResources().getDisplayMetrics());
    }

    private void setLanguage(String lang) {
        getSharedPreferences(PREFS, MODE_PRIVATE)
                .edit().putString(PREFS_LANG, lang).apply();
        recreate();
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        applyLocale();

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setBackground(new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{Color.rgb(26, 26, 46), Color.rgb(22, 33, 62), Color.rgb(15, 52, 96)}));
        root.setPadding(dp(20), dp(32), dp(20), dp(20));

        ScrollView scroll = new ScrollView(this);
        LinearLayout container = new LinearLayout(this);
        container.setOrientation(LinearLayout.VERTICAL);
        container.setGravity(Gravity.CENTER_HORIZONTAL);
        container.setPadding(dp(24), dp(28), dp(24), dp(28));
        container.setBackground(rounded(Color.argb(13, 255, 255, 255), dp(20)));
        container.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // ---- title ----
        TextView title = new TextView(this);
        title.setText("\uD83D\uDD10 " + getString(R.string.app_name));
        title.setTextColor(GOLD);
        title.setTextSize(22);
        title.setGravity(Gravity.CENTER);
        container.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText(getString(R.string.subtitle));
        subtitle.setTextColor(TEXT_DIMMER);
        subtitle.setTextSize(11);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(0, dp(4), 0, dp(24));
        container.addView(subtitle);

        // ---- tabs ----
        LinearLayout tabRow = new LinearLayout(this);
        tabRow.setOrientation(LinearLayout.HORIZONTAL);
        tabRow.setPadding(0, 0, 0, dp(8));
        tabRow.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        tabEncrypt = makeTab(getString(R.string.tab_encrypt));
        tabDecrypt = makeTab(getString(R.string.tab_decrypt));
        LinearLayout.LayoutParams tabLp = new LinearLayout.LayoutParams(
                0, dp(42), 1f);
        tabRow.addView(tabEncrypt, tabLp);
        tabRow.addView(tabDecrypt, tabLp);
        container.addView(tabRow);

        // ---- shared key row ----
        container.addView(label(getString(R.string.key_label)));
        LinearLayout keyRow = new LinearLayout(this);
        keyRow.setOrientation(LinearLayout.HORIZONTAL);
        keyRow.setGravity(Gravity.BOTTOM);

        keyInput = new EditText(this);
        keyInput.setSingleLine(true);
        keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        keyInput.setHint(getString(R.string.key_hint));
        keyInput.setHintTextColor(TEXT_DIMMER);
        styleField(keyInput, 1);
        keyRow.addView(keyInput, new LinearLayout.LayoutParams(0, dp(45), 1f));

        Button showBtn = new Button(this);
        showBtn.setText(getString(R.string.show));
        showBtn.setTextSize(12);
        showBtn.setTextColor(TEXT_DIM);
        showBtn.setBackground(rounded(Color.argb(26, 255, 255, 255), dp(10)));
        showBtn.setOnClickListener(v -> {
            if (keyInput.getInputType() == (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)) {
                keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
                showBtn.setText(getString(R.string.hide));
            } else {
                keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
                showBtn.setText(getString(R.string.show));
            }
        });
        keyRow.addView(showBtn, new LinearLayout.LayoutParams(dp(64), dp(45)));
        container.addView(keyRow);

        container.addView(divider());

        // ---- encrypt panel ----
        encryptPanel = new LinearLayout(this);
        encryptPanel.setOrientation(LinearLayout.VERTICAL);

        encryptPanel.addView(label(getString(R.string.plain_label)));
        plainInput = makeTextArea(getString(R.string.plain_hint), 3);
        encryptPanel.addView(plainInput);

        Button encBtn = mainButton(getString(R.string.btn_encrypt));
        encBtn.setOnClickListener(v -> doEncrypt());
        encryptPanel.addView(encBtn);

        plainResultBox = resultBox(getString(R.string.result_label));
        encryptPanel.addView(plainResultBox);
        plainResult = resultText(plainResultBox);

        Button copyPlain = copyButton(getString(R.string.copy));
        copyPlain.setOnClickListener(v -> copyToClipboard(plainResult, copyPlain));
        plainResultBox.addView(copyPlain);

        plainError = errorText();
        encryptPanel.addView(plainError);
        container.addView(encryptPanel);

        // ---- decrypt panel ----
        decryptPanel = new LinearLayout(this);
        decryptPanel.setOrientation(LinearLayout.VERTICAL);
        decryptPanel.setVisibility(View.GONE);

        decryptPanel.addView(label(getString(R.string.cipher_label)));
        cipherInput = makeTextArea(getString(R.string.cipher_hint), 4);
        decryptPanel.addView(cipherInput);

        Button decBtn = mainButton(getString(R.string.btn_decrypt));
        decBtn.setOnClickListener(v -> doDecrypt());
        decryptPanel.addView(decBtn);

        cipherResultBox = resultBox(getString(R.string.result_label_dec));
        decryptPanel.addView(cipherResultBox);
        cipherResult = resultText(cipherResultBox);

        Button copyCipher = copyButton(getString(R.string.copy));
        copyCipher.setOnClickListener(v -> copyToClipboard(cipherResult, copyCipher));
        cipherResultBox.addView(copyCipher);

        cipherError = errorText();
        decryptPanel.addView(cipherError);
        container.addView(decryptPanel);

        // ---- footer ----
        TextView tip = new TextView(this);
        tip.setText(getString(R.string.tip));
        tip.setTextColor(TEXT_DIMMER);
        tip.setTextSize(11);
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, dp(16), 0, dp(12));
        container.addView(tip);

        // ---- language selector ----
        container.addView(label(getString(R.string.language_label)));
        LinearLayout langRow = new LinearLayout(this);
        langRow.setOrientation(LinearLayout.HORIZONTAL);

        String[] langs = {"system", "zh", "en"};
        String[] labels = {getString(R.string.lang_system), getString(R.string.lang_zh), getString(R.string.lang_en)};
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        String curLang = sp.getString(PREFS_LANG, "system");

        for (int i = 0; i < langs.length; i++) {
            final String lang = langs[i];
            Button b = new Button(this);
            b.setText(labels[i]);
            b.setTextSize(12);
            b.setTextColor(lang.equals(curLang) ? TEXT_WHITE : TEXT_DIM);
            b.setBackground(rounded(lang.equals(curLang) ? GOLD : Color.argb(26, 255, 255, 255), dp(8)));
            b.setOnClickListener(v -> {
                if (!lang.equals(curLang)) {
                    setLanguage(lang);
                }
            });
            langRow.addView(b, new LinearLayout.LayoutParams(0, dp(38), 1f));
        }
        container.addView(langRow);

        scroll.addView(container);
        root.addView(scroll, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);

        switchTab(true);
    }

    // ---------- actions ----------

    private void doEncrypt() {
        String key = keyInput.getText().toString().trim();
        String plain = plainInput.getText().toString();
        if (key.isEmpty()) {
            showError(plainError, getString(R.string.err_no_key));
            return;
        }
        if (plain.isEmpty()) {
            showError(plainError, getString(R.string.err_no_plain));
            return;
        }
        try {
            String encrypted = CryptoHelper.encrypt(plain, key);
            plainResult.setText(encrypted);
            plainResultBox.setVisibility(View.VISIBLE);
            plainError.setVisibility(View.GONE);
        } catch (Exception e) {
            showError(plainError, getString(R.string.err_encrypt_prefix) + e.getMessage());
        }
    }

    private void doDecrypt() {
        String key = keyInput.getText().toString().trim();
        String cipher = cipherInput.getText().toString().trim();
        if (key.isEmpty()) {
            showError(cipherError, getString(R.string.err_no_key));
            return;
        }
        if (cipher.isEmpty()) {
            showError(cipherError, getString(R.string.err_no_cipher));
            return;
        }
        String decrypted = CryptoHelper.decrypt(cipher, key);
        if (decrypted == null) {
            showError(cipherError, getString(R.string.err_decrypt));
            return;
        }
        cipherResult.setText(decrypted);
        cipherResultBox.setVisibility(View.VISIBLE);
        cipherError.setVisibility(View.GONE);
    }

    private void showError(TextView tv, String msg) {
        tv.setText(msg);
        tv.setVisibility(View.VISIBLE);
    }

    private void copyToClipboard(TextView source, Button btn) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        cm.setPrimaryClip(ClipData.newPlainText("encryptor", source.getText()));
        btn.setText(getString(R.string.copied));
        Toast.makeText(this, getString(R.string.copied_toast), Toast.LENGTH_SHORT).show();
        btn.postDelayed(() -> btn.setText(getString(R.string.copy)), 2000);
    }

    private void switchTab(boolean encrypt) {
        tabEncrypt.setBackground(rounded(encrypt ? GOLD : Color.TRANSPARENT, dp(10)));
        tabEncrypt.setTextColor(encrypt ? TEXT_WHITE : TEXT_DIM);
        tabDecrypt.setBackground(rounded(!encrypt ? GOLD : Color.TRANSPARENT, dp(10)));
        tabDecrypt.setTextColor(!encrypt ? TEXT_WHITE : TEXT_DIM);
        encryptPanel.setVisibility(encrypt ? View.VISIBLE : View.GONE);
        decryptPanel.setVisibility(!encrypt ? View.VISIBLE : View.GONE);
    }

    // ---------- UI builders ----------

    private TextView makeTab(String text) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(14);
        t.setGravity(Gravity.CENTER);
        t.setBackground(rounded(Color.TRANSPARENT, dp(10)));
        t.setPadding(0, 0, 0, 0);
        t.setOnClickListener(v -> {
            boolean isEncrypt = t == tabEncrypt;
            switchTab(isEncrypt);
        });
        return t;
    }

    private TextView label(String s) {
        TextView l = new TextView(this);
        l.setText(s);
        l.setTextColor(TEXT_DIM);
        l.setTextSize(12);
        l.setPadding(0, dp(12), 0, dp(6));
        return l;
    }

    private void styleField(EditText et, float weight) {
        et.setTextColor(TEXT_WHITE);
        et.setTextSize(13);
        et.setBackground(rounded(FIELD_BG, dp(10)));
        et.setPadding(dp(12), dp(10), dp(12), dp(10));
    }

    private EditText makeTextArea(String hint, int lines) {
        EditText et = new EditText(this);
        et.setHint(hint);
        et.setHintTextColor(TEXT_DIMMER);
        et.setTextColor(TEXT_WHITE);
        et.setTextSize(13);
        et.setMinLines(lines);
        et.setMaxLines(8);
        et.setGravity(Gravity.TOP);
        et.setTypeface(Typeface.MONOSPACE);
        et.setBackground(rounded(FIELD_BG, dp(10)));
        et.setPadding(dp(12), dp(10), dp(12), dp(10));
        return et;
    }

    private Button mainButton(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextSize(15);
        b.setTextColor(TEXT_WHITE);
        b.setBackground(roundedGradient(GOLD, GOLD_DARK, dp(12)));
        b.setPadding(dp(12), dp(10), dp(12), dp(10));
        return b;
    }

    private LinearLayout resultBox(String labelText) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackground(rounded(Color.argb(77, 0, 0, 0), dp(12)));
        box.setPadding(dp(14), dp(12), dp(14), dp(12));
        box.setVisibility(View.GONE);

        TextView labelTv = new TextView(this);
        labelTv.setTextColor(GOLD);
        labelTv.setTextSize(10);
        labelTv.setText(labelText);
        box.addView(labelTv);
        return box;
    }

    private TextView resultText(LinearLayout box) {
        TextView tv = new TextView(this);
        tv.setTextColor(GREEN);
        tv.setTextSize(12);
        tv.setTypeface(Typeface.MONOSPACE);
        tv.setPadding(0, dp(8), 0, dp(8));
        box.addView(tv);
        return tv;
    }

    private Button copyButton(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextSize(11);
        b.setTextColor(GREEN);
        b.setBackground(rounded(Color.argb(38, 168, 255, 120), dp(8)));
        return b;
    }

    private TextView errorText() {
        TextView e = new TextView(this);
        e.setTextColor(ERROR_RED);
        e.setTextSize(12);
        e.setPadding(0, dp(8), 0, 0);
        e.setVisibility(View.GONE);
        return e;
    }

    private View divider() {
        View v = new View(this);
        v.setBackgroundColor(Color.argb(20, 255, 255, 255));
        v.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
        v.setPadding(0, dp(14), 0, dp(14));
        return v;
    }

    private GradientDrawable rounded(int color, int radiusPx) {
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(color);
        gd.setCornerRadius(radiusPx);
        return gd;
    }

    private GradientDrawable roundedGradient(int top, int bottom, int radiusPx) {
        GradientDrawable gd = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM, new int[]{top, bottom});
        gd.setCornerRadius(radiusPx);
        return gd;
    }

    private int dp(int v) {
        return Math.round(getResources().getDisplayMetrics().density * v);
    }
}
