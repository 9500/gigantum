import Toybox.Application;
import Toybox.Lang;
import Toybox.WatchUi;

//! Gigantum: a big-digit watch face in the style of Gigantus.
class GigantumApp extends Application.AppBase {

    private var _view as GigantumView?;

    public function initialize() {
        AppBase.initialize();
    }

    public function onStart(state as Dictionary?) as Void {
    }

    public function onStop(state as Dictionary?) as Void {
    }

    public function getInitialView() as [Views] or [Views, InputDelegates] {
        var view = new GigantumView();
        _view = view;
        return [view, new GigantumDelegate(view)];
    }

    //! Settings changed, either in Garmin Connect or in the on-watch menu.
    public function onSettingsChanged() as Void {
        var view = _view;
        if (view != null) {
            view.reloadSettings();
        }
        WatchUi.requestUpdate();
    }

    //! On-watch settings: hold UP > Watch Face > Customize.
    public function getSettingsView() as [Views] or [Views, InputDelegates] or Null {
        Config.load();
        return [new SettingsMenu(), new SettingsMenuDelegate()];
    }
}
