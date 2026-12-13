package com.systools.encryptor;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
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
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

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

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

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
        title.setText("\uD83D\uDD10 我的密码箱");
        title.setTextColor(GOLD);
        title.setTextSize(22);
        title.setGravity(Gravity.CENTER);
        container.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("本地加解密 · 全程不经服务器 · 传输零泄漏");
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

        tabEncrypt = makeTab("加密密码");
        tabDecrypt = makeTab("解密密文");
        LinearLayout.LayoutParams tabLp = new LinearLayout.LayoutParams(
                0, dp(42), 1f);
        tabRow.addView(tabEncrypt, tabLp);
        tabRow.addView(tabDecrypt, tabLp);
        container.addView(tabRow);

        // ---- shared key row ----
        container.addView(label("共享密钥"));
        LinearLayout keyRow = new LinearLayout(this);
        keyRow.setOrientation(LinearLayout.HORIZONTAL);
        keyRow.setGravity(Gravity.BOTTOM);

        keyInput = new EditText(this);
        keyInput.setSingleLine(true);
        keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        keyInput.setHint("输入共享密钥...");
        keyInput.setHintTextColor(TEXT_DIMMER);
        styleField(keyInput, 1);
        keyRow.addView(keyInput, new LinearLayout.LayoutParams(0, dp(45), 1f));

        Button showBtn = new Button(this);
        showBtn.setText("显示");
        showBtn.setTextSize(12);
        showBtn.setTextColor(TEXT_DIM);
        showBtn.setBackground(rounded(Color.argb(26, 255, 255, 255), dp(10)));
        showBtn.setOnClickListener(v -> {
            if (keyInput.getInputType() == (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)) {
                keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
                showBtn.setText("隐藏");
            } else {
                keyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
                showBtn.setText("显示");
            }
        });
        keyRow.addView(showBtn, new LinearLayout.LayoutParams(dp(64), dp(45)));
        container.addView(keyRow);

        container.addView(divider());

        // ---- encrypt panel ----
        encryptPanel = new LinearLayout(this);
        encryptPanel.setOrientation(LinearLayout.VERTICAL);

        encryptPanel.addView(label("需要加密的内容"));
        plainInput = makeTextArea("输入需要加密的内容，例如：MyPassword123!", 3);
        encryptPanel.addView(plainInput);

        Button encBtn = mainButton("立即加密");
        encBtn.setOnClickListener(v -> doEncrypt());
        encryptPanel.addView(encBtn);

        plainResultBox = resultBox();
        encryptPanel.addView(plainResultBox);
        plainResult = resultText(plainResultBox);

        Button copyPlain = copyButton("复制");
        copyPlain.setOnClickListener(v -> copyToClipboard(plainResult, copyPlain));
        plainResultBox.addView(copyPlain);

        plainError = errorText();
        encryptPanel.addView(plainError);
        container.addView(encryptPanel);

        // ---- decrypt panel ----
        decryptPanel = new LinearLayout(this);
        decryptPanel.setOrientation(LinearLayout.VERTICAL);
        decryptPanel.setVisibility(View.GONE);

        decryptPanel.addView(label("密文（粘贴加密后的字符串）"));
        cipherInput = makeTextArea("粘贴加密字符串...", 4);
        decryptPanel.addView(cipherInput);

        Button decBtn = mainButton("立即解密");
        decBtn.setOnClickListener(v -> doDecrypt());
        decryptPanel.addView(decBtn);

        cipherResultBox = resultBox();
        decryptPanel.addView(cipherResultBox);
        cipherResult = resultText(cipherResultBox);

        Button copyCipher = copyButton("复制");
        copyCipher.setOnClickListener(v -> copyToClipboard(cipherResult, copyCipher));
        cipherResultBox.addView(copyCipher);

        cipherError = errorText();
        decryptPanel.addView(cipherError);
        container.addView(decryptPanel);

        // ---- footer ----
        TextView tip = new TextView(this);
        tip.setText("纯前端计算 · 不联网 · 不存储 · 刷新即清空");
        tip.setTextColor(TEXT_DIMMER);
        tip.setTextSize(11);
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, dp(16), 0, 0);
        container.addView(tip);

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
            showError(plainError, "请先输入共享密钥");
            return;
        }
        if (plain.isEmpty()) {
            showError(plainError, "请输入要加密的密码");
            return;
        }
        try {
            String encrypted = CryptoHelper.encrypt(plain, key);
            plainResult.setText(encrypted);
            plainResultBox.setVisibility(View.VISIBLE);
            plainError.setVisibility(View.GONE);
        } catch (Exception e) {
            showError(plainError, "加密失败：" + e.getMessage());
        }
    }

    private void doDecrypt() {
        String key = keyInput.getText().toString().trim();
        String cipher = cipherInput.getText().toString().trim();
        if (key.isEmpty()) {
            showError(cipherError, "请先输入共享密钥");
            return;
        }
        if (cipher.isEmpty()) {
            showError(cipherError, "请粘贴加密字符串");
            return;
        }
        String decrypted = CryptoHelper.decrypt(cipher, key);
        if (decrypted == null) {
            showError(cipherError, "解密失败，请检查密钥是否正确");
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
        btn.setText("已复制");
        Toast.makeText(this, "已复制到剪贴板", Toast.LENGTH_SHORT).show();
        btn.postDelayed(() -> btn.setText("复制"), 2000);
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
        t.setOnClickListener(v -> switchTab(text.equals("加密密码")));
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

    private LinearLayout resultBox() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackground(rounded(Color.argb(77, 0, 0, 0), dp(12)));
        box.setPadding(dp(14), dp(12), dp(14), dp(12));
        box.setVisibility(View.GONE);

        TextView labelTv = new TextView(this);
        labelTv.setTextColor(GOLD);
        labelTv.setTextSize(10);
        labelTv.setText("RESULT");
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
