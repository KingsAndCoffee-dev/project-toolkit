(function () {
  "use strict";

  var nextId = 0;
  var activeMenu = null;
  var pointerDownMenu = null;
  var removalObserver = null;
  var listenersBound = false;

  function isInsideRoot(root, e) {
    if (e.target && typeof e.target.nodeType === "number" && root.contains(e.target)) {
      return true;
    }
    if (typeof e.composedPath === "function") {
      return e.composedPath().indexOf(root) !== -1;
    }
    return false;
  }

  function startRemovalObserver(root) {
    if (typeof MutationObserver !== "function") return;
    if (!removalObserver) {
      removalObserver = new MutationObserver(function () {
        if (activeMenu && !activeMenu.root.isConnected) {
          activeMenu.close(false);
        }
      });
    } else {
      removalObserver.disconnect();
    }

    var observed = false;
    if (typeof root.getRootNode === "function") {
      var node = root.getRootNode();
      while (node && node !== root) {
        removalObserver.observe(node, { childList: true, subtree: true });
        observed = true;
        if (node === document) break;
        node =
          node.host && typeof node.host.getRootNode === "function"
            ? node.host.getRootNode()
            : null;
      }
    }
    if (!observed && document) {
      removalObserver.observe(document, { childList: true, subtree: true });
    }
  }

  function stopRemovalObserver() {
    if (removalObserver) {
      removalObserver.disconnect();
    }
  }

  function clearPointerDown() {
    pointerDownMenu = null;
  }

  function onDocOutside(e) {
    if (!activeMenu) return;
    if (!activeMenu.root.isConnected) {
      activeMenu.close(false);
      return;
    }
    if (!isInsideRoot(activeMenu.root, e)) {
      activeMenu.close(false);
    }
  }

  function onDocFocusIn(e) {
    if (!activeMenu) return;
    if (!activeMenu.root.isConnected) {
      activeMenu.close(false);
      return;
    }
    if (!isInsideRoot(activeMenu.root, e)) {
      activeMenu.close(false);
    }
  }

  function onDocKeyDown(e) {
    if (!activeMenu) return;
    if (!activeMenu.root.isConnected) {
      activeMenu.close(false);
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      activeMenu.close(true);
    }
  }

  function onWindowResize() {
    if (!activeMenu) return;
    if (!activeMenu.root.isConnected) {
      activeMenu.close(false);
      return;
    }
    activeMenu.position();
  }

  function onWindowScroll(e) {
    if (!activeMenu) return;
    if (!activeMenu.root.isConnected) {
      activeMenu.close(false);
      return;
    }
    if (e.target === activeMenu.list) return;
    activeMenu.position();
  }

  function ensureListeners() {
    if (listenersBound) return;
    listenersBound = true;
    document.addEventListener("pointerdown", onDocOutside, true);
    document.addEventListener("click", onDocOutside, true);
    document.addEventListener("focusin", onDocFocusIn, true);
    document.addEventListener("keydown", onDocKeyDown, false);
    window.addEventListener("pointerup", clearPointerDown, true);
    window.addEventListener("pointercancel", clearPointerDown, true);
    window.addEventListener("mouseup", clearPointerDown, true);
    window.addEventListener("resize", onWindowResize);
    window.addEventListener("scroll", onWindowScroll, true);
  }

  function isSpaceKey(key) {
    return key === " " || key === "Spacebar";
  }

  function dotMenu(label, items) {
    ensureListeners();

    var menuLabel = label != null && String(label).trim() !== "" ? String(label) : "Menu";
    var listId = "dm-list-" + ++nextId;
    var isOpen = false;

    var root = document.createElement("div");
    root.className = "dm-root";

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "dm-btn";
    btn.textContent = "\u22EE";
    btn.setAttribute("aria-label", menuLabel);
    btn.setAttribute("aria-haspopup", "menu");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", listId);

    var list = document.createElement("div");
    list.className = "dm-list";
    list.id = listId;
    list.setAttribute("role", "menu");
    list.setAttribute("aria-label", menuLabel);
    list.tabIndex = -1;
    list.hidden = true;

    var enabledButtons = [];
    var sourceItems = Array.isArray(items) ? items : [];

    for (var i = 0; i < sourceItems.length; i++) {
      var spec = sourceItems[i];
      if (!spec || typeof spec !== "object") continue;

      var itemBtn = document.createElement("button");
      itemBtn.type = "button";
      itemBtn.className = "dm-item";
      itemBtn.setAttribute("role", "menuitem");
      itemBtn.tabIndex = -1;

      var labelSpan = document.createElement("span");
      labelSpan.className = "dm-label";
      labelSpan.textContent = spec.text != null ? String(spec.text) : "";
      itemBtn.appendChild(labelSpan);

      if (spec.hint != null && String(spec.hint) !== "") {
        var hintSpan = document.createElement("span");
        hintSpan.className = "dm-hint";
        hintSpan.textContent = String(spec.hint);
        itemBtn.appendChild(hintSpan);
      }

      var disabled = Boolean(spec.disabled);
      if (disabled) {
        itemBtn.disabled = true;
        itemBtn.setAttribute("aria-disabled", "true");
        itemBtn.classList.add("dm-disabled");
      } else {
        enabledButtons.push(itemBtn);
      }

      (function (itemSpec, isDisabled) {
        itemBtn.addEventListener("click", function (e) {
          e.stopPropagation();
          if (isDisabled) return;
          activate(itemSpec, e, false);
        });

        itemBtn.addEventListener("keydown", function (e) {
          if (e.key === "Enter" || isSpaceKey(e.key)) {
            e.preventDefault();
            e.stopPropagation();
            if (isDisabled) return;
            activate(itemSpec, e, true);
          }
        });
      })(spec, disabled);

      list.appendChild(itemBtn);
    }

    function activate(itemSpec, event, returnFocus) {
      close(returnFocus);
      if (typeof itemSpec.onClick === "function") {
        itemSpec.onClick(event);
      }
    }

    function focusEnabled(index) {
      if (enabledButtons.length === 0) {
        list.focus({ preventScroll: true });
        return;
      }
      var count = enabledButtons.length;
      var target = ((index % count) + count) % count;
      var item = enabledButtons[target];
      item.focus({ preventScroll: true });
      if (typeof item.scrollIntoView === "function") {
        item.scrollIntoView({ block: "nearest" });
      }
    }

    function moveFocus(delta) {
      if (enabledButtons.length === 0) {
        list.focus({ preventScroll: true });
        return;
      }
      var current = enabledButtons.indexOf(document.activeElement);
      if (current === -1) {
        focusEnabled(delta > 0 ? 0 : enabledButtons.length - 1);
      } else {
        focusEnabled(current + delta);
      }
    }

    function position() {
      if (!isOpen) return;
      var vw = document.documentElement.clientWidth || window.innerWidth;
      var vh = document.documentElement.clientHeight || window.innerHeight;
      var pad = 8;
      var gap = 6;

      list.style.visibility = "hidden";
      list.style.maxWidth = Math.max(160, vw - pad * 2) + "px";
      list.style.maxHeight = Math.max(120, vh - pad * 2) + "px";
      list.style.left = "0px";
      list.style.top = "0px";

      var btnRect = btn.getBoundingClientRect();
      var listRect = list.getBoundingClientRect();
      var offsetX = listRect.left;
      var offsetY = listRect.top;
      var menuW = listRect.width;
      var menuH = listRect.height;

      var x = btnRect.right - menuW;
      if (x < pad) {
        x = btnRect.left;
      }
      x = Math.max(pad, Math.min(x, vw - pad - menuW));

      var y = btnRect.bottom + gap;
      var fitsBelow = y + menuH <= vh - pad;
      var fitsAbove = btnRect.top - gap - menuH >= pad;
      if (!fitsBelow && (fitsAbove || btnRect.top > vh - btnRect.bottom)) {
        y = btnRect.top - gap - menuH;
      }
      y = Math.max(pad, Math.min(y, vh - pad - menuH));

      list.style.left = Math.round(x - offsetX) + "px";
      list.style.top = Math.round(y - offsetY) + "px";
      list.style.visibility = "";
    }

    var controller = {
      root: root,
      list: list,
      close: close,
      position: position
    };

    function open(focusMode) {
      if (isOpen || !root.isConnected) return;
      if (activeMenu && activeMenu !== controller) {
        activeMenu.close(false);
      }
      isOpen = true;
      activeMenu = controller;
      startRemovalObserver(root);
      root.classList.add("dm-open");
      btn.setAttribute("aria-expanded", "true");
      list.hidden = false;
      list.scrollTop = 0;
      position();

      if (focusMode === "last") {
        focusEnabled(enabledButtons.length - 1);
      } else {
        focusEnabled(0);
      }
    }

    function close(returnFocus) {
      if (!isOpen) return;
      isOpen = false;
      if (activeMenu === controller) {
        activeMenu = null;
        stopRemovalObserver();
      }
      if (pointerDownMenu === controller) {
        pointerDownMenu = null;
      }
      root.classList.remove("dm-open");
      btn.setAttribute("aria-expanded", "false");
      list.hidden = true;
      if (returnFocus && btn.isConnected) {
        btn.focus();
      }
    }

    function onRootPointerDown() {
      if (isOpen) {
        pointerDownMenu = controller;
      }
    }

    root.addEventListener("pointerdown", onRootPointerDown, true);
    root.addEventListener("mousedown", onRootPointerDown, true);

    root.addEventListener("focusout", function (e) {
      if (!isOpen) return;
      if (e.relatedTarget) {
        if (typeof e.relatedTarget.nodeType !== "number" || !root.contains(e.relatedTarget)) {
          close(false);
        }
        return;
      }
      if (pointerDownMenu !== controller) {
        close(false);
      }
    });

    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (isOpen) {
        close(true);
      } else {
        open("first");
      }
    });

    btn.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || isSpaceKey(e.key)) {
        e.preventDefault();
        e.stopPropagation();
        if (isOpen) {
          close(true);
        } else {
          open("first");
        }
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        e.stopPropagation();
        if (!isOpen) {
          open("first");
        } else {
          focusEnabled(0);
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        e.stopPropagation();
        if (!isOpen) {
          open("last");
        } else {
          focusEnabled(enabledButtons.length - 1);
        }
      } else if (e.key === "Escape" && isOpen) {
        e.preventDefault();
        e.stopPropagation();
        close(true);
      }
    });

    list.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        e.stopPropagation();
        moveFocus(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        e.stopPropagation();
        moveFocus(-1);
      } else if (e.key === "Home") {
        e.preventDefault();
        e.stopPropagation();
        focusEnabled(0);
      } else if (e.key === "End") {
        e.preventDefault();
        e.stopPropagation();
        focusEnabled(enabledButtons.length - 1);
      } else if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        close(true);
      }
    });

    root.appendChild(btn);
    root.appendChild(list);
    return root;
  }

  dotMenu.isOpen = function () {
    if (activeMenu && !activeMenu.root.isConnected) {
      activeMenu.close(false);
    }
    return activeMenu !== null;
  };

  window.dotMenu = dotMenu;
})();
