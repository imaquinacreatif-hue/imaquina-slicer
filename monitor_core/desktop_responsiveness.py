"""Keep this desktop WebView responsive when another application has focus."""
import os
FLAGS=('--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows')
def configure(env=None):
 env=os.environ if env is None else env
 current=env.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS','')
 for flag in FLAGS:
  if flag not in current.split():current+=' '+flag
 env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']=current.strip()
 return env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']
