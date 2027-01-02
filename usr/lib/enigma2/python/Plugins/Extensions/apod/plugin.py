#!/usr/bin/python3
# -*- coding: utf-8 -*-

import logging
from json import dump as json_dump, load as json_load
from os import listdir, makedirs, remove
from os.path import exists, join
from re import search
from twisted.internet import reactor, threads
from enigma import ePicLoad, eServiceReference, getDesktop
from Components.ActionMap import HelpableActionMap
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.List import List
from Components.config import (
    ConfigSelection,
    ConfigSubsection,
    config,
    getConfigListEntry
)

from Screens.InfoBar import MoviePlayer
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Plugins.Plugin import PluginDescriptor
from Tools.LoadPixmap import LoadPixmap

from .google_translate import trans
from . import _, __version__
from .updater import UpdateNotifier
from . import nasa
"""
#########################################################
#                                                       #
#  APOD - Astronomy Picture of the Day Plugin           #
#  Created by Lululla (https://github.com/Belfagor2005) #
#  License: CC BY-NC-SA 4.0                             #
#  https://creativecommons.org/licenses/by-nc-sa/4.0    #
#  Last Modified: "16:45 - 20251122"                    #
#                                                       #
#  Credits:                                             #
#  - Original concept by Lululla                        #
#  - API integration with                               #
#    NASA's Astronomy Picture of the Day API            #
#  - Image downloader                                   #
#  - Image display and handling                         #
#  - Data caching system                                #
#  - Custom settings configuration                      #
#  - Advanced error logging                             #
#  - User interface and display components              #
#  - Security enhancements & URL validation             #
#  - Multi-format image support (JPG/PNG/GIF/TIFF)      #
#  - Animated GIF support                               #
#  - YouTube video playback                             #
#  - Smart cache management                             #
#                                                       #
#  Usage of this code without proper attribution        #
#  is strictly prohibited.                              #
#  For modifications and redistribution,                #
#  please maintain this credit header.                  #
#########################################################
"""
__author__ = "Lululla"

screen_width = getDesktop(0).size().width()
title_plug = 'Picture of The Day - Nasa %s by %s' % (__version__, __author__)
plugin_path = '/usr/lib/enigma2/python/Plugins/Extensions/apod'
CACHE_DIR = "/tmp/apod_cache/"

if not exists(CACHE_DIR):
    makedirs(CACHE_DIR)

TMP_IMG_PNG = join(CACHE_DIR, "apod.png")
TMP_IMG_JPG = join(CACHE_DIR, "apod.jpg")
TMP_IMG_GIF = join(CACHE_DIR, "apod.gif")
TMP_LOG = join(CACHE_DIR, "apod_debug.log")
TMP_JSON = join(CACHE_DIR, "apod_response.json")
DEFAULT_IMAGE = join(plugin_path, "res/icons/default_apod_image.jpg")
logger = logging.getLogger(title_plug)


# === Logging initialization ===
def init_logging():
    """
    Initializes logging for the APOD plugin.
    Logs are written to /tmp/apod_cache/apod_debug.log
    """
    handler = logging.FileHandler(TMP_LOG, mode='w', encoding='utf-8')
    formatter = logging.Formatter('[%(asctime)s] %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.info("=== APOD DEBUG START ===")


init_logging()

# === Config initialization ===
config.plugins.apod = ConfigSubsection()
config.plugins.apod.count = ConfigSelection(
    default="50",
    choices=[(str(x), str(x)) for x in range(50, 1050, 50)]
)
config.plugins.apod.sort_order = ConfigSelection(
    default="Descending",
    choices=[
        ("Default", "Default"),
        ("Ascending", "Ascending"),
        ("Descending", "Descending")
    ]
)
config.plugins.apod.fetch_mode = ConfigSelection(
    default="recent",
    choices=[
        ("random", _("Random")),
        ("recent", _("Recent (date range)"))
    ]
)


class APODConfigScreen(ConfigListScreen, Screen):
    screen_width = getDesktop(0).size().width()
    if screen_width == 2560:
        skin = """
        <screen name="APODConfigScreen" position="center,center" size="2560,1440" title="APOD Plugin Settings" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="2560,1440" alphatest="off" scale="1" zPosition="-1" />
            <widget name="config" position="100,200" size="2360,1000" itemHeight="90" scrollbarMode="showOnDemand" />
            <widget name="key_green" position="500,1240" size="500,100" font="Regular;60" halign="center" valign="center" backgroundColor="#008000" />
            <widget name="key_red" position="1400,1240" size="500,100" font="Regular;60" halign="center" valign="center" backgroundColor="#FF0000" />
            <widget name="title" position="100,80" size="2360,100" font="Regular;64" valign="center" halign="center" backgroundColor="#2a70a4" />
        </screen>"""
    elif screen_width == 1920:
        skin = """
        <screen name="APODConfigScreen" position="center,center" size="1920,1080" title="APOD Plugin Settings" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="1920,1080" alphatest="off" zPosition="-1" />
            <widget name="config" position="75,150" size="1770,750" itemHeight="68" scrollbarMode="showOnDemand" />
            <widget name="key_green" position="375,930" size="375,75" font="Regular;45" halign="center" valign="center" backgroundColor="#008000" />
            <widget name="key_red" position="1050,930" size="375,75" font="Regular;45" halign="center" valign="center" backgroundColor="#FF0000" />
            <widget name="title" position="75,60" size="1770,75" font="Regular;48" valign="center" halign="center" backgroundColor="#2a70a4" />
        </screen>"""
    else:  # HD 1280x720
        skin = """
        <screen name="APODConfigScreen" position="center,center" size="1280,720" title="APOD Plugin Settings" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="1280,720" alphatest="off" scale="1" zPosition="-1" />
            <widget name="config" position="50,100" size="1180,500" itemHeight="45" scrollbarMode="showOnDemand" />
            <widget name="key_green" position="250,620" size="250,50" font="Regular;30" halign="center" valign="center" backgroundColor="#008000" />
            <widget name="key_red" position="700,620" size="250,50" font="Regular;30" halign="center" valign="center" backgroundColor="#FF0000" />
            <widget name="title" position="50,40" size="1180,50" font="Regular;32" valign="center" halign="center" backgroundColor="#2a70a4" />
        </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)

        self.setTitle(_("APOD Plugin Settings"))
        self["title"] = Label(_("APOD Plugin Settings"))
        self["key_green"] = Label(_("Save"))
        self["key_red"] = Label(_("Cancel"))

        self.list = [
            getConfigListEntry(
                _("Number of APODs to fetch:"),
                config.plugins.apod.count),
            getConfigListEntry(
                _("Fetch mode:"),
                config.plugins.apod.fetch_mode),
            # nuova
            getConfigListEntry(
                _("Sort order:"),
                config.plugins.apod.sort_order),
            getConfigListEntry(
                _("Notify new versions:"),
                config.plugins.apod_update.notify)
        ]
        ConfigListScreen.__init__(self, self.list)

        self["actions"] = HelpableActionMap(
            self, "ApodActions",
            {
                "ok": self.keySave,
                "cancel": self.keyCancel,
                "green": self.keySave,
                "red": self.keyCancel
            }, -1)

    def keySave(self):
        for x in self["config"].list:
            x[1].save()

        self.close(True)

    def keyCancel(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)


class PictureMixin(object):
    """Show a downloaded file in the "image" widget"""

    def show_picture(self, path):
        widget = self["image"].instance
        if widget is None:
            return False
        try:
            pixmap = None
            if not path.endswith(".gif"):
                pixmap = LoadPixmap(path)
            if pixmap is None:
                return self._decode(path)
            widget.setPixmap(pixmap)
            self["image"].show()
            return True
        except Exception as e:
            logger.exception("Display error: {}".format(e))
            return False

    def _decode(self, path):
        """Second way, for the formats that LoadPixmap does not know"""
        size = self["image"].instance.size()
        self.picload = ePicLoad()
        try:
            self.picload.PictureData.get().append(self._decoded)
        except AttributeError:
            self.picload_conn = self.picload.PictureData.connect(self._decoded)
        self.picload.setPara(
            (size.width(), size.height(), 1, 1, False, 1, "#00000000"))
        return self.picload.startDecode(path) == 0

    def _decoded(self, info=None):
        pixmap = self.picload.getData() if self.picload else None
        if pixmap is not None and self["image"].instance:
            self["image"].instance.setPixmap(pixmap)
            self["image"].show()


class SplashScreen(PictureMixin, Screen):
    screen_width = getDesktop(0).size().width()
    if screen_width == 2560:
        skin = """
        <screen name="SplashScreen" position="center,center" size="2560,1440" flags="wfNoBorder">
            <widget name="image" position="0,0" size="2560,1240" zPosition="1" alphatest="off" scale="1"/>
            <widget name="text" position="8,1236" size="2544,200" font="Regular;80" valign="center" halign="center" zPosition="2"/>
        </screen>"""
    elif screen_width == 1920:
        skin = """
        <screen name="SplashScreen" position="center,center" size="1920,1080" flags="wfNoBorder">
            <widget name="image" position="0,0" size="1920,930" zPosition="1" alphatest="off" scale="1"/>
            <widget name="text" position="6,927" size="1908,150" font="Regular;60" valign="center" halign="center" zPosition="2"/>
        </screen>"""
    else:  # HD 1280x720
        skin = """
        <screen name="SplashScreen" position="center,center" size="1280,720" flags="wfNoBorder">
            <widget name="image" position="0,0" size="1280,620" zPosition="1" alphatest="off" scale="1" />
            <widget name="text" position="4,618" size="1274,100" font="Regular;40" valign="center" halign="center" zPosition="2" />
        </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        self["image"] = Pixmap()
        self["text"] = Label(_("Loading Astronomy Picture of the Day..."))
        self["actions"] = HelpableActionMap(
            self, "ApodActions",
            {
                "ok": self.show_list,
                "cancel": self.close
            }, -1
        )
        self.opened = False
        self.gone = False
        self.onClose.append(self._mark_closed)
        self.onLayoutFinish.append(self.start_loading)

    def _mark_closed(self):
        self.gone = True

    def start_loading(self):
        """Today's picture, loaded in background: no API key needed"""
        threads.deferToThread(self.load_apod).addCallbacks(
            self.show_image, self.load_failed)

    def load_apod(self):
        data = nasa.latest()
        logger.info("Today's APOD: {}".format(data["title"]))
        return data["title"], nasa.picture(data)

    def load_failed(self, failure):
        logger.error("Splash: {}".format(failure))
        if not self.gone:
            self["text"].setText(_("Failed to load APOD"))
            reactor.callLater(3, self.show_list)

    def show_image(self, result):
        if self.gone:
            return
        title, path = result
        self["text"].setText(title)
        if not self.show_picture(path):
            logger.error("Cannot show {}".format(path))
        reactor.callLater(3, self.show_list)

    def show_list(self):
        """Open the ArchiveScreen and close this splash."""
        if self.opened or self.gone:
            return
        self.opened = True
        self.session.openWithCallback(self.close, ArchiveScreen)


class ArchiveScreen(Screen):
    screen_width = getDesktop(0).size().width()
    if screen_width == 2560:
        skin = """
        <screen name="ArchiveScreen" position="center,center" size="2560,1440" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="2560,1440" alphatest="off" scale="1" zPosition="-3" cornerRadius="90" />
            <ePixmap position="0,0" size="2560,1440" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/backgtr.png" alphatest="off" scale="1" zPosition="-2" cornerRadius="90" />
            <widget source="list" render="Listbox" position="12,118" size="2198,1184" transparent="1" itemHeight="120" enableWrapAround="1" scrollbarMode="showNever">
                <convert type="TemplatedMultiContent">
                    {
                        "template": [
                            MultiContentEntryPixmapAlphaBlend(
                                pos=(20, 10),
                                size=(100, 100),
                                png=0
                            ),
                            MultiContentEntryText(
                                pos=(140, 10),
                                size=(2200, 50),
                                font=0,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=1
                            ),
                            MultiContentEntryText(
                                pos=(140, 60),
                                size=(2200, 50),
                                font=1,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=2
                            )
                        ],
                        "fonts": [gFont("Regular", 48), gFont("Regular", 44)],
                        "itemHeight": 120
                    }
                </convert>
            </widget>
            <widget name="title" position="10,10" size="2560,100" font="Regular; 64" transparent="1" zPosition="3" halign="center" />
            <widget name="status" position="10,1310" size="2406,100" font="Regular;56" halign="center" />
            <eLabel name="" position="2310,219" size="150,150" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="1" text="MENU" />
            <eLabel name="" position="2310,395" size="150,150" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="1" text="OK" />
            <eLabel name="" position="2316,580" size="150,150" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="1" text="INFO" />
            <eLabel name="" position="2320,770" size="150,150" backgroundColor="#2a70a4" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="1" text="SEARCH" />
            <eLabel name="" position="2325,975" size="150,150" backgroundColor="#9f1313" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="1" text="EXIT" />
        </screen>
        """
    elif screen_width == 1920:
        skin = """
        <screen name="ArchiveScreen" position="center,center" size="1920,1080" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="1920,1080" alphatest="off" scale="1" zPosition="-3" cornerRadius="45" />
            <ePixmap position="0,0" size="1920,1080" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/backgtr.png" alphatest="off" scale="1" zPosition="-2" cornerRadius="45" />
            <widget source="list" render="Listbox" position="9,89" size="1648,888" transparent="1" itemHeight="90" enableWrapAround="1" scrollbarMode="showNever">
                <convert type="TemplatedMultiContent">
                    {
                        "template": [
                            MultiContentEntryPixmapAlphaBlend(
                                pos=(15, 8),
                                size=(75, 75),
                                png=0
                            ),
                            MultiContentEntryText(
                                pos=(105, 8),
                                size=(1650, 38),
                                font=0,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=1
                            ),
                            MultiContentEntryText(
                                pos=(105, 45),
                                size=(1650, 38),
                                font=1,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=2
                            )
                        ],
                        "fonts": [gFont("Regular", 36), gFont("Regular", 33)],
                        "itemHeight": 90
                    }
                </convert>
            </widget>
            <widget name="title" position="8,8" size="1920,75" font="Regular; 48" transparent="1" zPosition="3" halign="center" />
            <widget name="status" position="8,985" size="1805,75" font="Regular;42" halign="center" />
            <eLabel name="" position="1732,164" size="113,113" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="60" font="Regular; 26" zPosition="1" text="MENU" />
            <eLabel name="" position="1732,296" size="113,113" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="60" font="Regular; 26" zPosition="1" text="OK" />
            <eLabel name="" position="1737,435" size="113,113" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="60" font="Regular; 26" zPosition="1" text="INFO" />
            <eLabel name="" position="1740,578" size="113,113" backgroundColor="#2a70a4" halign="center" valign="center" transparent="0" cornerRadius="60" font="Regular; 26" zPosition="1" text="SEARCH" />
            <eLabel name="" position="1743,731" size="113,113" backgroundColor="#9f1313" halign="center" valign="center" transparent="0" cornerRadius="60" font="Regular; 26" zPosition="1" text="EXIT" />
        </screen>
        """
    else:  # HD 1280x720
        skin = """
        <screen name="ArchiveScreen" position="center,center" size="1280,720" flags="wfNoBorder">
            <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/back.png" position="0,0" size="1280,720" alphatest="off" scale="1" zPosition="-3" cornerRadius="30" />
            <ePixmap position="0,0" size="1280,720" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/apod/res/icons/backgtr.png" alphatest="off" scale="1" zPosition="-2" cornerRadius="30" />
            <widget source="list" render="Listbox" position="6,59" size="1099,592" transparent="1" itemHeight="60" enableWrapAround="1" scrollbarMode="showNever">
                <convert type="TemplatedMultiContent">
                    {
                        "template": [
                            MultiContentEntryPixmapAlphaBlend(
                                pos=(10, 5),
                                size=(50, 50),
                                png=0
                            ),
                            MultiContentEntryText(
                                pos=(70, 5),
                                size=(1100, 25),
                                font=0,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=1
                            ),
                            MultiContentEntryText(
                                pos=(70, 30),
                                size=(1100, 25),
                                font=1,
                                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                text=2
                            )
                        ],
                        "fonts": [gFont("Regular", 24), gFont("Regular", 22)],
                        "itemHeight": 60
                    }
                </convert>
            </widget>
            <widget name="title" position="5,5" size="1280,50" font="Regular; 32" transparent="1" zPosition="3" halign="center" />
            <widget name="status" position="5,657" size="1203,50" font="Regular;28" halign="center" />
            <eLabel name="" position="1155,109" size="75,75" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="1" text="MENU" />
            <eLabel name="" position="1155,197" size="75,75" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="1" text="OK" />
            <eLabel name="" position="1158,290" size="75,75" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="1" text="INFO" />
            <eLabel name="" position="1160,385" size="75,75" backgroundColor="#2a70a4" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="1" text="SEARCH" />
            <eLabel name="" position="1162,487" size="75,75" backgroundColor="#9f1313" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="1" text="EXIT" />
        </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        self["list"] = List([], enableWrapAround=True)
        self["status"] = Label(_("Loading..."))
        self["title"] = Label(title_plug)
        self.search_active = False
        self.gone = False
        self.onClose.append(self._mark_closed)
        self.raw_data = []
        self.view_data = []     # the entries of the list, in its order
        self.icons = {
            "image": self.load_pixmap("icon_image.png"),
            "video": self.load_pixmap("icon_video.png"),
            "gif": self.load_pixmap("icon_gif.png")
        }

        self["actions"] = HelpableActionMap(
            self, "ApodActions",
            {
                "ok": self.show_details,
                "green": self.show_details,
                "menu": self.open_config,
                "cancel": self.closeApod,
                "red": self.closeApod,
                "blue": self.search_apod,
                "info": self.show_info
            }, -1)

        self.onLayoutFinish.append(self.start_loading)
        self.onLayoutFinish.append(UpdateNotifier(self).start)

    def _mark_closed(self):
        self.gone = True

    def load_pixmap(self, filename):
        """
        Load an icon from the plugin's resources.
        If not found, return a default 'unknown' icon.
        """
        try:
            path = join(plugin_path, "res", "icons", filename)
            if exists(path):
                pixmap = LoadPixmap(path)
                if pixmap:
                    logger.info("Loaded icon: {}".format(filename))
                    return pixmap
                else:
                    logger.warning(
                        "Failed to load pixmap: {}".format(filename))

            # Fallback
            fallback = join(plugin_path, "res", "icons", "icon_unknown.png")
            return LoadPixmap(fallback) if exists(fallback) else None

        except Exception as e:
            logger.error("Error loading pixmap {}: {}".format(filename, e))
            return None

    def start_loading(self):
        """Load the list in background"""
        self["status"].setText(_("Loading fresh APOD data..."))
        threads.deferToThread(self.fetch_data).addCallbacks(
            self.on_data_fetched,
            self.on_data_error
        )

    def fetch_data(self):
        """APOD entries: random or the most recent ones."""
        count = int(config.plugins.apod.count.value)
        if config.plugins.apod.fetch_mode.value == "random":
            data = nasa.random(count)
        else:
            data = nasa.recent(count)
        logger.info("Received {} entries".format(len(data)))
        if not data:
            raise ValueError("empty list")
        with open(TMP_JSON, 'w') as f:
            json_dump(data, f)
        return data

    def on_data_fetched(self, data):
        """
        Called once fresh data is fetched.
        """
        if self.gone:
            return
        logger.info("Data length: {}".format(len(data) if data else 0))

        if not data:
            logger.warning("No fresh data received")
            self["status"].setText(_("Error loading data. Try later."))
            self["list"].setList([])
            return

        self.raw_data = data
        self.search_active = False
        self.build_list(data)

    def on_data_error(self, failure):
        """Handle errors in data fetching"""
        logger.error("=== DATA ERROR ===")
        logger.error("Error: {}".format(failure))
        # Prova a caricare dalla cache
        cached_data = self.load_cached_data()
        self.on_data_fetched(cached_data)

    def load_cached_data(self):
        """Load data from cache if present"""
        try:
            if exists(TMP_JSON):
                with open(TMP_JSON, 'r') as f:
                    data = json_load(f)
                logger.info("Loaded {} entries from cache".format(len(data)))
                return data
            return []
        except Exception as e:
            logger.error("Failed to load cache: {}".format(e))
            return []

    def build_list(self, data):
        """Build list entries from fetched APOD data"""
        if not data:
            self["status"].setText(_("Error loading data. Try later."))
            logger.warning("No data to build list")
            return

        sort_order = config.plugins.apod.sort_order.value
        logger.info(
            "Building list with {} entries, sort order: {}".format(
                len(data), sort_order))

        try:
            if sort_order == "Ascending":
                data.sort(key=lambda x: x.get("date", ""))
            elif sort_order == "Descending":
                data.sort(key=lambda x: x.get("date", ""), reverse=True)

            self.view_data = data
            list_items = []
            for item in data:
                try:
                    media_type = item.get("media_type", "image")
                    url = item.get("url", "")

                    if item.get("hdurl", "").lower().endswith(".gif"):
                        icon_type = "gif"
                    elif media_type == "video":
                        icon_type = "video"
                    else:
                        icon_type = "image"

                    list_items.append((
                        self.icons.get(icon_type),      # Icon
                        item.get("date", "N/A"),        # Date
                        item.get("title", "Untitled"),  # Title
                        url,                            # Image or video URL
                        item.get("explanation", ""),    # Description
                        media_type                      # Media type
                    ))
                except Exception as e:
                    logger.warning("Skipped invalid APOD entry: {}".format(e))
                    continue

            logger.info("Built list with {} entries".format(len(list_items)))
            self["list"].setList(list_items)
            self["status"].setText(
                _("Found {} entries").format(
                    len(list_items)))

        except Exception as e:
            logger.error("Build list failed: {}".format(e))
            self["status"].setText(_("Error building list"))

    def show_details(self):
        """
        Opens the DetailScreen with the currently selected APOD entry.
        """
        selected_index = self["list"].getIndex()
        if selected_index is not None and \
                0 <= selected_index < len(self.view_data):
            entry = self.view_data[selected_index]
            self.session.open(DetailScreen, entry)

    def show_info(self):
        """
        Show a message box with the title and explanation of the selected APOD entry.
        """
        idx = self["list"].getIndex()
        if idx is not None and 0 <= idx < len(self.view_data):
            entry = self.view_data[idx]
            title = entry.get("title", "No Title")
            explanation = entry.get("explanation", "No Description")
            # Translate title and explanation
            translated_title = trans(title)
            translated_explanation = trans(explanation)
            self.session.open(
                MessageBox,
                "Title: {}\n\nExplanation:\n{}".format(
                    translated_title,
                    translated_explanation),
                MessageBox.TYPE_INFO)

    def search_apod(self):
        self.session.openWithCallback(
            self.on_search_entered,
            VirtualKeyBoard,
            title=_("Search..."),
            text=""
        )

    def on_search_entered(self, result):
        if not result:
            return
        term = result.lower()
        self.filtered_data = [
            e for e in self.raw_data if term in e.get(
                "title", "").lower()]
        self.search_active = True
        self.build_list(self.filtered_data)
        self["status"].setText(
            _("Search results: {}".format(len(self.filtered_data))))

    def open_config(self):
        """
        Opens the plugin's configuration screen.
        When the user closes it, reload the APOD list with the new settings.
        """
        self.session.openWithCallback(
            self._on_config_closed,
            APODConfigScreen
        )

    def _on_config_closed(self, result):
        """
        Called when APODConfigScreen closes.
        'result' è True se l'utente ha premuto OK, False su Cancel.
        Se OK, rilanciamo il caricamento.
        """
        if result:
            logger.info("Configuration changed — reloading APOD list")
            self.start_loading()

    def closeApod(self):
        """
        Performs cleanup before closing the screen.
        """
        if self.search_active:
            self.search_active = False
            self.build_list(self.raw_data)
            self["status"].setText(
                _("Found " + str(len(self.raw_data)) + " entries"))
        else:
            self.clean_cache()
            self.close()

    def clean_cache(self):
        """Remove temporary cache directory if it exists."""
        try:
            for f in listdir(CACHE_DIR):
                if f.startswith("pic_"):
                    remove(join(CACHE_DIR, f))
            logger.info("Cleaned media cache")
        except Exception as e:
            logger.exception("Cache cleanup error: {}".format(e))


class DetailScreen(PictureMixin, Screen):
    screen_width = getDesktop(0).size().width()
    if screen_width == 2560:
        skin = """
        <screen name="DetailScreen" position="center,center" size="2560,1440" flags="wfNoBorder">
            <widget name="image" position="2,148" size="2556,840" alphatest="off" scale="1" cornerRadius="180" zPosition="3" />
            <widget name="date" position="1670,10" size="700,120" font="Regular;52" halign="right" valign="center" zPosition="3" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="title" position="10,10" size="1660,120" font="Regular;64" halign="center" valign="center" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="description" position="0,996" size="2562,440" font="Regular;52" transparent="1" zPosition="3" />
            <eLabel name="" position="2398,10" size="140,140" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="80" font="Regular; 34" zPosition="3" text="INFO" />
        </screen>"""
    elif screen_width == 1920:
        skin = """
        <screen name="DetailScreen" position="center,center" size="1600,900" flags="wfNoBorder">
            <widget name="image" position="75,72" size="1459,586" alphatest="off" scale="1" cornerRadius="90" zPosition="3" />
            <widget name="date" position="1160,5" size="350,60" font="Regular;26" halign="right" valign="center" zPosition="3" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="title" position="80,5" size="1075,60" font="Regular;32" halign="center" valign="center" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="description" position="12,662" size="1569,237" font="Regular;26" transparent="1" zPosition="3" />
            <eLabel name="" position="1520,0" size="70,70" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="3" text="INFO" />
        </screen>"""
    else:  # HD 1280x720
        skin = """
        <screen name="DetailScreen" position="center,center" size="1280,720" flags="wfNoBorder">
            <widget name="image" position="1,74" size="1280,420" alphatest="off" scale="1" cornerRadius="90" zPosition="3" />
            <widget name="date" position="835,5" size="350,60" font="Regular;26" halign="right" valign="center" zPosition="3" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="title" position="5,5" size="830,60" font="Regular;32" halign="center" valign="center" backgroundGradient="#2a70a4,mint,lmsb,horizontal" />
            <widget name="description" position="0,498" size="1282,220" font="Regular;26" transparent="1" zPosition="3" />
            <eLabel name="" position="1199,5" size="70,70" backgroundColor="#002a2a2a" halign="center" valign="center" transparent="0" cornerRadius="40" font="Regular; 17" zPosition="3" text="INFO" />
        </screen>"""

    def __init__(self, session, data):
        Screen.__init__(self, session)
        self.session = session
        self.data = data
        self.active = True
        self["image"] = Pixmap()
        self["description"] = Label("")

        # Translate title
        title_raw = self.data.get("title", "")
        self.translated_title = trans(title_raw) if title_raw else ""
        self["title"] = Label(self.translated_title)

        # Translate date if it contains month names (e.g. "2026 April 18")
        date_raw = self.data.get("date", "")
        if date_raw and any(c.isalpha() for c in date_raw):
            date_trans = trans(date_raw)
        else:
            date_trans = date_raw
        self["date"] = Label(date_trans)

        self["actions"] = HelpableActionMap(
            self, "ApodActions",
            {
                "ok": self.on_ok,
                "cancel": self.close,
                "info": self.show_info
            }, -1
        )

        self.onLayoutFinish.append(self.load_media)

    def load_media(self):
        """Picture, text and address of the video, loaded in background"""
        self["description"].setText(_("Loading image..."))
        threads.deferToThread(self.load_all).addCallbacks(
            self.show_all, self.handle_error)

    def load_all(self):
        data = self.data
        if not data.get("complete"):
            try:
                data = nasa.entry(data["date"])
                self.data.update(data)
            except Exception as e:
                logger.error("Entry {}: {}".format(self.data["date"], e))
        text = self.data.get("explanation_translated")
        if not text:
            text = trans(self.data.get("explanation", ""))
            self.data["explanation_translated"] = text
        path = None
        try:
            path = nasa.picture(self.data)
        except Exception as e:
            logger.error("Picture {}: {}".format(self.data["date"], e))
        return path, text

    def show_all(self, result):
        if not self.active:
            return
        path, text = result
        if self.data.get("media_type") == "video":
            text = _("Press OK to play video") + "\n" + text
        elif path is None:
            text = _("Image not available") + "\n" + text
        self["description"].setText(text)
        if path:
            self.show_picture(path)

    def on_ok(self):
        if not self.active:
            return
        if self.data.get("media_type") == "video":
            self.play_video()
        else:
            self.load_media()

    def play_video(self):
        url = self.data.get("video", "")
        logger.info("Playing video: {}".format(url))
        if url.split("?")[0].lower().endswith(
                (".mp4", ".webm", ".mov", ".m4v")):
            self.open_player(url)
            return
        found = search(r"(?:v=|youtu\.be/|embed/)([\w-]+)", url)
        if not found:
            self.session.open(
                MessageBox,
                _("Unsupported video URL"),
                MessageBox.TYPE_INFO,
                timeout=5)
            return
        self["description"].setText(_("Loading..."))
        threads.deferToThread(self.find_stream, found.group(1)).addCallbacks(
            self.open_youtube, self.video_error)

    @staticmethod
    def find_stream(video):
        try:
            from yt_dlp import YoutubeDL
        except ImportError:
            from youtube_dl import YoutubeDL
        with YoutubeDL({"format": "best", "quiet": True}) as ydl:
            return ydl.extract_info(
                "https://www.youtube.com/watch?v=" + video,
                download=False)["url"]

    def open_youtube(self, url):
        if self.active:
            self.restore_text()
            self.open_player(url)

    def restore_text(self):
        self["description"].setText(
            _("Press OK to play video") + "\n" +
            self.data.get("explanation_translated", ""))

    def open_player(self, url):
        stream = eServiceReference(4097, 0, url)
        stream.setName(self.data.get("title", "APOD Video"))
        self.session.open(MoviePlayer, stream)

    def video_error(self, failure):
        logger.error("Video playback error: {}".format(failure))
        if not self.active:
            return
        self.restore_text()
        text = _("Video playback failed")
        if failure.check(ImportError):
            text = _('Please install "YoutubeDL" plugin!')
        self.session.open(MessageBox, text, MessageBox.TYPE_ERROR, timeout=8)

    def show_info(self):
        title = self.translated_title or trans(
            self.data.get("title", "No Title"))
        explanation = self.data.get("explanation_translated") or trans(
            self.data.get("explanation", "No Description"))
        msg = "{}\n\n{}".format(title, explanation)
        self.session.open(MessageBox, msg, MessageBox.TYPE_INFO)

    def handle_error(self, failure):
        logger.error("Error loading entry: {}".format(failure))
        if self.active:
            self["description"].setText(_("Failed to load image."))

    def close(self):
        self.active = False
        self.picload = None
        Screen.close(self)


def main(session, **kwargs):
    """Main entry point"""
    logger.info("=== APOD PLUGIN START ===")
    session.open(SplashScreen)


def plugins(**kwargs):
    return [PluginDescriptor(
        name="NASA APOD Viewer",
        description=_(title_plug),
        where=PluginDescriptor.WHERE_PLUGINMENU,
        icon='logo.png',
        fnc=main
    )]


Plugins = plugins
