import Toybox.Application;
import Toybox.Lang;
import Toybox.WatchUi;

//! On-watch settings. Each list setting opens a sub-menu of its options;
//! toggles flip in place.
class SettingsMenu extends WatchUi.Menu2 {

    public function initialize() {
        Menu2.initialize({:title => Rez.Strings.SettingsTitle});
        for (var id = 0; id < Config.COUNT; id++) {
            if (Config.isToggle(id)) {
                addItem(new WatchUi.ToggleMenuItem(Config.title(id), null, id, Config.v[id] == 1, null));
            } else {
                addItem(new WatchUi.MenuItem(Config.title(id), Config.labels(id)[Config.v[id]], id, null));
            }
        }
    }
}

class SettingsMenuDelegate extends WatchUi.Menu2InputDelegate {

    public function initialize() {
        Menu2InputDelegate.initialize();
    }

    public function onSelect(item as MenuItem) as Void {
        var id = item.getId() as Number;
        if (item instanceof WatchUi.ToggleMenuItem) {
            Config.set(id, item.isEnabled() ? 1 : 0);
            Application.getApp().onSettingsChanged();
            return;
        }
        var labels = Config.labels(id);
        var menu = new WatchUi.Menu2({:title => Config.title(id)});
        for (var i = 0; i < labels.size(); i++) {
            menu.addItem(new WatchUi.MenuItem(labels[i], null, i, null));
        }
        menu.setFocus(Config.v[id]);
        WatchUi.pushView(menu, new ChoiceDelegate(id, item), WatchUi.SLIDE_LEFT);
    }
}

//! Handles the option list of one setting.
class ChoiceDelegate extends WatchUi.Menu2InputDelegate {

    private var _id as Number;
    private var _parentItem as MenuItem;

    public function initialize(id as Number, parentItem as MenuItem) {
        Menu2InputDelegate.initialize();
        _id = id;
        _parentItem = parentItem;
    }

    public function onSelect(item as MenuItem) as Void {
        var value = item.getId() as Number;
        Config.set(_id, value);
        _parentItem.setSubLabel(Config.labels(_id)[value]);
        Application.getApp().onSettingsChanged();
        WatchUi.popView(WatchUi.SLIDE_RIGHT);
    }
}
