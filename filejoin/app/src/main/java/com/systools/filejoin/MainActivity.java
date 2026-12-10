package com.systools.filejoin;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.view.View;
import android.widget.Button;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class MainActivity extends Activity {

    private static final int REQ_FIRST = 1;
    private static final int REQ_SECOND = 2;
    private static final int BUFFER_SIZE = 64 * 1024;

    private Uri firstUri;
    private Uri secondUri;
    private TextView tvFirst;
    private TextView tvSecond;
    private TextView tvStatus;
    private View progressRow;
    private ProgressBar progressBar;
    private TextView tvProgress;
    private Button btnJoin;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        tvFirst = findViewById(R.id.tv_first);
        tvSecond = findViewById(R.id.tv_second);
        tvStatus = findViewById(R.id.tv_status);

        Button btnFirst = findViewById(R.id.btn_first);
        Button btnSecond = findViewById(R.id.btn_second);
        btnJoin = findViewById(R.id.btn_join);
        progressRow = findViewById(R.id.progress_row);
        progressBar = findViewById(R.id.progress_bar);
        tvProgress = findViewById(R.id.tv_progress);

        btnFirst.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                pickFile(REQ_FIRST);
            }
        });
        btnSecond.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                pickFile(REQ_SECOND);
            }
        });
        btnJoin.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                joinFiles();
            }
        });
    }

    private void pickFile(int requestCode) {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, requestCode);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null || data.getData() == null) {
            return;
        }
        Uri uri = data.getData();
        try {
            getContentResolver().takePersistableUriPermission(
                    uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
        } catch (Exception ignored) {
            // Some providers do not support persistable permissions; reading still works.
        }
        String name = displayName(uri);
        if (requestCode == REQ_FIRST) {
            firstUri = uri;
            tvFirst.setText(name);
        } else if (requestCode == REQ_SECOND) {
            secondUri = uri;
            tvSecond.setText(name);
        }
        tvStatus.setText("");
        progressRow.setVisibility(View.GONE);
    }

    private String displayName(Uri uri) {
        String name = null;
        ContentResolver resolver = getContentResolver();
        Cursor cursor = resolver.query(uri, null, null, null, null);
        if (cursor != null) {
            try {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0 && cursor.moveToFirst()) {
                    name = cursor.getString(index);
                }
            } finally {
                cursor.close();
            }
        }
        if (name == null) {
            String last = uri.getLastPathSegment();
            name = last == null ? "file" : last;
        }
        return name;
    }

    private void joinFiles() {
        if (firstUri == null || secondUri == null) {
            toast("Select both files first");
            return;
        }
        final String outputName = "join" + stripExtension(displayName(firstUri));
        final long totalBytes = fileSize(firstUri) + fileSize(secondUri);

        progressRow.setVisibility(View.VISIBLE);
        btnJoin.setEnabled(false);
        tvStatus.setText("Joining...");
        progressBar.setIndeterminate(totalBytes <= 0);
        if (totalBytes > 0) {
            progressBar.setProgress(0);
            tvProgress.setText("0%");
        } else {
            tvProgress.setText("...");
        }

        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    OutputStream out = openOutputStream(outputName);
                    final long[] copied = {0};
                    try {
                        copy(firstUri, out, copied, totalBytes);
                        copy(secondUri, out, copied, totalBytes);
                        out.flush();
                    } finally {
                        out.close();
                    }
                    runOnUiThread(new Runnable() {
                        @Override
                        public void run() {
                            progressBar.setIndeterminate(false);
                            progressBar.setProgress(100);
                            tvProgress.setText("100%");
                            btnJoin.setEnabled(true);
                            tvStatus.setText("Saved to Downloads/" + outputName);
                            toast("Joined: " + outputName);
                        }
                    });
                } catch (final IOException e) {
                    runOnUiThread(new Runnable() {
                        @Override
                        public void run() {
                            btnJoin.setEnabled(true);
                            String msg = "Join failed: " + e.getMessage();
                            tvStatus.setText(msg);
                            toast(msg);
                        }
                    });
                }
            }
        }).start();
    }

    private long fileSize(Uri uri) {
        Cursor cursor = getContentResolver().query(
                uri, new String[]{OpenableColumns.SIZE}, null, null, null);
        if (cursor != null) {
            try {
                int index = cursor.getColumnIndex(OpenableColumns.SIZE);
                if (index >= 0 && cursor.moveToFirst()) {
                    long size = cursor.getLong(index);
                    return size > 0 ? size : 0;
                }
            } finally {
                cursor.close();
            }
        }
        return 0;
    }

    private OutputStream openOutputStream(String name) throws IOException {
        ContentValues values = new ContentValues();
        values.put(MediaStore.Downloads.DISPLAY_NAME, name);
        values.put(MediaStore.Downloads.MIME_TYPE, "application/octet-stream");
        values.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
        Uri item = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
        if (item == null) {
            throw new IOException("Cannot create output file");
        }
        OutputStream out = getContentResolver().openOutputStream(item);
        if (out == null) {
            throw new IOException("Cannot open output file");
        }
        return out;
    }

    private void copy(final Uri uri, OutputStream out, final long[] copied,
                      final long totalBytes) throws IOException {
        InputStream in = getContentResolver().openInputStream(uri);
        if (in == null) {
            throw new IOException("Cannot open input file");
        }
        byte[] buffer = new byte[BUFFER_SIZE];
        final int[] lastPercent = {-1};
        try {
            int read;
            while ((read = in.read(buffer)) != -1) {
                out.write(buffer, 0, read);
                copied[0] += read;
                if (totalBytes > 0) {
                    final int percent = (int) Math.min(99, copied[0] * 100 / totalBytes);
                    if (percent > lastPercent[0]) {
                        lastPercent[0] = percent;
                        runOnUiThread(new Runnable() {
                            @Override
                            public void run() {
                                progressBar.setProgress(percent);
                                tvProgress.setText(percent + "%");
                            }
                        });
                    }
                }
            }
        } finally {
            in.close();
        }
    }

    private static String stripExtension(String name) {
        int dot = name.lastIndexOf('.');
        if (dot > 0) {
            return name.substring(0, dot);
        }
        return name;
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }
}
