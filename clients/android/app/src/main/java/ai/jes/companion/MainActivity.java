package ai.jes.companion;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.widget.*;
import android.view.ViewGroup;
import android.text.InputType;
import java.net.URI;

public class MainActivity extends Activity {
    private WebView web;
    private URI origin;
    private EditText endpoint;
    private static URI validate(String value) throws Exception {
        URI u = new URI(value.trim());
        if (!"https".equalsIgnoreCase(u.getScheme()) || u.getHost()==null || u.getUserInfo()!=null || u.getRawQuery()!=null || u.getRawFragment()!=null || !(u.getRawPath()==null || u.getRawPath().isEmpty() || u.getRawPath().equals("/"))) throw new IllegalArgumentException("Use an HTTPS server origin only.");
        return new URI("https",null,u.getHost(),u.getPort(),null,null,null);
    }
    private int port(URI u){return u.getPort()==-1?443:u.getPort();}
    private boolean allowed(String value){try{URI u=new URI(value);return origin!=null && "https".equalsIgnoreCase(u.getScheme()) && u.getUserInfo()==null && origin.getHost().equalsIgnoreCase(u.getHost()) && port(origin)==port(u);}catch(Exception e){return false;}}
    @Override public void onCreate(Bundle state){super.onCreate(state);setup();}
    private void setup(){
        LinearLayout layout=new LinearLayout(this);layout.setOrientation(LinearLayout.VERTICAL);layout.setPadding(24,32,24,24);
        TextView label=new TextView(this);label.setText("JES AI · Secure server connection");layout.addView(label);
        endpoint=new EditText(this);endpoint.setHint("https://jes.example.org");endpoint.setSingleLine(true);endpoint.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);layout.addView(endpoint);
        Button connect=new Button(this);connect.setText("Connect");layout.addView(connect);connect.setOnClickListener(v->{try{origin=validate(endpoint.getText().toString());open();}catch(Exception e){endpoint.setError("Enter a valid HTTPS server origin.");}});
        setContentView(layout);
    }
    private void open(){
        LinearLayout layout=new LinearLayout(this);layout.setOrientation(LinearLayout.VERTICAL);Button back=new Button(this);back.setText("Disconnect / change server");layout.addView(back);
        web=new WebView(this);layout.addView(web,new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,0,1));
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setJavaScriptCanOpenWindowsAutomatically(false);s.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient(){@Override public void onPermissionRequest(PermissionRequest request){request.deny();}});
        web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){return !allowed(request.getUrl().toString());}@Override public void onReceivedSslError(WebView view,SslErrorHandler handler,android.net.http.SslError error){handler.cancel();}});
        back.setOnClickListener(v->disconnect());setContentView(layout);web.loadUrl(origin.toString()+"/static/companion/index.html");
    }
    private void disconnect(){if(web!=null){web.stopLoading();web.destroy();web=null;}origin=null;CookieManager.getInstance().removeAllCookies(ignored->{CookieManager.getInstance().flush();setup();});}
    @Override protected void onDestroy(){if(web!=null){web.stopLoading();web.destroy();web=null;}CookieManager.getInstance().removeAllCookies(null);super.onDestroy();}
}
