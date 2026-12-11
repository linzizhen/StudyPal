/**
 * StudyPal 单页应用
 *
 * 结构：
 *  - state        全局状态（当前页、搭子、情绪档位等）
 *  - 页面渲染器    每个 section 一个 render 函数
 *  - 事件委托     导航、快捷跳转、任务筛选统一在 document 上处理
 */
(function (window, document) {
  'use strict';

  var API = window.API;

  var state = {
    section: 'home',
    buddyId: 'xiaodou',
    moodLevel: 5,
    taskFilter: 'all',
    emotions: []
  };

  // ============================================================
  // 工具
  // ============================================================

  function $(id) { return document.getElementById(id); }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === 'text') node.textContent = attrs[key];
      else if (key === 'class') node.className = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) {
      node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    });
    return node;
  }

  function setText(id, value) {
    var node = $(id);
    if (node) node.textContent = value;
  }

  function escapeHtml(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
  }

  var toastTimer = null;
  function toast(message, type) {
    var node = $('toast');
    if (!node) return;
    node.textContent = message;
    node.setAttribute('data-type', type || 'info');
    node.classList.add('show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { node.classList.remove('show'); }, 2600);
  }

  function emptyState(icon, text, actionLabel, actionGoto) {
    var children = [
      el('div', { class: 'empty-state-icon', 'aria-hidden': 'true', text: icon }),
      el('p', { class: 'empty-state-text', text: text })
    ];
    if (actionLabel) {
      children.push(el('button', {
        class: 'btn btn-secondary btn-sm',
        type: 'button',
        'data-goto': actionGoto || '',
        text: actionLabel
      }));
    }
    var wrap = el('div', { class: 'empty-state' }, children);
    return wrap;
  }

  // ============================================================
  // 导航
  // ============================================================

  function showSection(name) {
    if (!$('section-' + name)) name = 'home';
    state.section = name;

    document.querySelectorAll('.page-section').forEach(function (section) {
      section.classList.toggle('hidden', section.id !== 'section-' + name);
    });
    document.querySelectorAll('.nav-item').forEach(function (item) {
      item.classList.toggle('active', item.dataset.section === name);
    });

    var renderers = {
      home: renderHome,
      buddy: renderBuddy,
      study: renderStudy,
      tasks: renderTasks,
      diary: renderDiary,
      achievements: renderAchievements,
      settings: renderSettings
    };
    if (renderers[name]) renderers[name]();
  }

  document.addEventListener('click', function (event) {
    var nav = event.target.closest('.nav-item');
    if (nav) { showSection(nav.dataset.section); return; }

    var goto = event.target.closest('[data-goto]');
    if (goto) { showSection(goto.dataset.goto); return; }

    var filter = event.target.closest('[data-task-filter]');
    if (filter) {
      state.taskFilter = filter.dataset.taskFilter;
      document.querySelectorAll('[data-task-filter]').forEach(function (button) {
        button.className = 'btn btn-sm ' + (button.dataset.taskFilter === state.taskFilter ? 'btn-secondary' : 'btn-ghost');
      });
      renderTaskList();
    }
  });

  // ============================================================
  // 首页
  // ============================================================

  function renderHome() {
    API.studyStats().then(function (data) {
      var stats = data.stats || {};
      setText('home-today-hours', (stats.today_hours || 0).toFixed(1));
      setText('home-streak', stats.streak_days || 0);
      setText('home-week-hours', (stats.week_hours || 0).toFixed(1));

      var goalMinutes = 60;
      var percent = Math.min(100, Math.round((stats.today_minutes || 0) / goalMinutes * 100));
      setText('home-progress-tag', percent + '%');
      setText('home-progress-text', percent
        ? '今天已经完成 ' + percent + '% 的学习目标，继续加油。'
        : '还没有学习记录，从一个小任务开始吧。');
      var fill = $('home-progress-fill');
      if (fill) fill.style.width = percent + '%';
      var bar = $('home-progress');
      if (bar) bar.setAttribute('aria-valuenow', String(percent));
    }).catch(function (error) { toast(error.message, 'error'); });

    API.taskStats().then(function (data) {
      setText('home-tasks', (data.stats || {}).completed || 0);
    }).catch(function () {});

    API.tasks('pending').then(function (data) {
      var box = $('home-todo');
      if (!box) return;
      var pending = (data.tasks || []).slice(0, 3);
      box.innerHTML = '';
      if (!pending.length) {
        box.appendChild(emptyState('✅', '今天还没有待办', '去添加一个', 'tasks'));
        return;
      }
      pending.forEach(function (task) {
        box.appendChild(el('div', { class: 'list-item' }, [
          el('div', { class: 'list-item-main' }, [
            el('div', { class: 'list-item-title', text: task.title })
          ])
        ]));
      });
    }).catch(function () {});

    API.achievements().then(function (data) {
      var box = $('home-achievements');
      if (!box) return;
      var unlocked = (data.achievements || []).filter(function (a) { return a.unlocked; }).slice(0, 3);
      box.innerHTML = '';
      if (!unlocked.length) {
        box.appendChild(emptyState('🏅', '还没有点亮徽章', '去看全部成就', 'achievements'));
        return;
      }
      unlocked.forEach(function (achievement) {
        box.appendChild(el('div', { class: 'list-item' }, [
          el('span', { class: 'badge-icon', 'aria-hidden': 'true', text: achievement.icon }),
          el('div', { class: 'list-item-main' }, [
            el('div', { class: 'list-item-title', text: achievement.name }),
            el('div', { class: 'list-item-meta', text: achievement.description })
          ])
        ]));
      });
    }).catch(function () {});

    API.buddyLevel().then(function (data) {
      var level = data.level || {};
      setText('home-name', '');
      var caring = $('home-caring');
      if (caring && level.name) {
        caring.innerHTML = '';
        caring.appendChild(el('div', { class: 'bubble bubble-buddy' },
          ['你现在是「' + level.name + '」，连续学习 ' + (level.days || 0) + ' 天啦。']));
        caring.appendChild(el('button', { class: 'btn btn-secondary btn-sm', type: 'button', 'data-goto': 'buddy', text: '去和搭子聊聊' }));
      }
    }).catch(function () {});
  }

  // ============================================================
  // 搭子
  // ============================================================

  function renderBuddy() {
    API.buddyRoles().then(function (data) {
      var box = $('buddy-roles');
      if (!box) return;
      box.innerHTML = '';
      (data.roles || []).forEach(function (role) {
        var button = el('button', {
          class: 'mood',
          type: 'button',
          'aria-pressed': String(role.id === state.buddyId),
          role: 'radio'
        }, [
          el('span', { class: 'mood-emoji', 'aria-hidden': 'true', text: role.name.slice(0, 1) }),
          el('span', { text: role.name })
        ]);
        button.addEventListener('click', function () {
          state.buddyId = role.id;
          box.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
          button.setAttribute('aria-pressed', 'true');
          API.switchRole(role.id).catch(function () {});
          appendBubble('buddy', role.greeting);
        });
        box.appendChild(button);
      });
    }).catch(function (error) { toast(error.message, 'error'); });
  }

  function appendBubble(kind, text, isError) {
    var box = $('buddy-messages');
    if (!box) return;
    var bubble = el('div', {
      class: 'bubble ' + (kind === 'user' ? 'bubble-user' : 'bubble-buddy') + (isError ? ' bubble-error' : '')
    }, [text]);
    box.appendChild(bubble);
    box.scrollTop = box.scrollHeight;
  }

  function sendBuddyMessage() {
    var input = $('buddy-input');
    var button = $('btn-send-buddy');
    var text = input ? input.value.trim() : '';
    if (!text) return;

    input.value = '';
    appendBubble('user', text);
    if (button) button.disabled = true;

    API.buddyChat(state.buddyId, text)
      .then(function (data) { appendBubble('buddy', data.reply || '…'); })
      .catch(function (error) { appendBubble('buddy', error.message, true); })
      .then(function () { if (button) button.disabled = false; });
  }

  // ============================================================
  // 学习
  // ============================================================

  function renderStudy() {
    API.studyStats().then(function (data) {
      var stats = data.stats || {};
      setText('study-today', stats.today_minutes || 0);
      setText('study-week', (stats.week_hours || 0).toFixed(1));
      setText('study-streak', stats.streak_days || 0);
      setText('study-sessions', stats.total_sessions || 0);

      var startBtn = $('btn-study-start');
      if (startBtn) {
        startBtn.textContent = stats.is_studying ? '学习中…' : '开始学习';
        startBtn.disabled = !!stats.is_studying;
      }
    }).catch(function (error) { toast(error.message, 'error'); });

    var list = $('study-recent');
    if (list) {
      list.innerHTML = '';
      list.appendChild(emptyState('⏱️', '还没有学习记录，点「开始学习」试试', '开始学习', 'study'));
    }
  }

  // ============================================================
  // 待办
  // ============================================================

  function renderTasks() {
    renderTaskList();
  }

  function renderTaskList() {
    var list = $('task-list');
    if (!list) return;

    API.tasks(state.taskFilter).then(function (data) {
      var tasks = data.tasks || [];
      list.innerHTML = '';

      API.taskStats().then(function (statsData) {
        var stats = statsData.stats || {};
        setText('tasks-summary', stats.completed + ' / ' + stats.total);
      }).catch(function () {});

      if (!tasks.length) {
        list.appendChild(emptyState('✅', '这里还没有任务', '写一个待办', 'tasks'));
        return;
      }

      tasks.forEach(function (task) {
        var done = task.status === 'completed';
        var item = el('div', { class: 'list-item' + (done ? ' task-done' : '') }, [
          el('div', { class: 'list-item-main' }, [
            el('div', { class: 'list-item-title', text: task.title }),
            el('div', { class: 'list-item-meta', text: (task.created_at || '').slice(0, 10) })
          ])
        ]);

        if (!done) {
          var doneBtn = el('button', { class: 'btn btn-sm btn-secondary', type: 'button', text: '完成' });
          doneBtn.addEventListener('click', function () {
            API.completeTask(task.id).then(renderTaskList).catch(function (e) { toast(e.message, 'error'); });
          });
          item.appendChild(doneBtn);
        }

        var delBtn = el('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-label': '删除任务 ' + task.title, text: '删除' });
        delBtn.addEventListener('click', function () {
          API.deleteTask(task.id).then(renderTaskList).catch(function (e) { toast(e.message, 'error'); });
        });
        item.appendChild(delBtn);
        list.appendChild(item);
      });
    }).catch(function (error) { toast(error.message, 'error'); });
  }

  // ============================================================
  // 日记
  // ============================================================

  function renderDiary() {
    API.emotions().then(function (data) {
      state.emotions = data.emotions || [];
      var grid = $('mood-grid');
      if (!grid) return;
      grid.innerHTML = '';
      state.emotions.forEach(function (emotion) {
        var button = el('button', {
          class: 'mood',
          type: 'button',
          'aria-pressed': String(emotion.level === state.moodLevel),
          title: emotion.label
        }, [
          el('span', { class: 'mood-emoji', 'aria-hidden': 'true', text: emotion.emoji }),
          el('span', { text: emotion.label })
        ]);
        button.addEventListener('click', function () {
          state.moodLevel = emotion.level;
          grid.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
          button.setAttribute('aria-pressed', 'true');
        });
        grid.appendChild(button);
      });
    }).catch(function (error) { toast(error.message, 'error'); });

    loadDiaryList();
  }

  function loadDiaryList() {
    API.diaries(20).then(function (data) {
      var list = $('diary-list');
      if (!list) return;
      list.innerHTML = '';
      var entries = data.entries || [];
      if (!entries.length) {
        list.appendChild(emptyState('📔', '还没有日记，写下今天的心情吧', '写第一篇', 'diary'));
        return;
      }
      entries.forEach(function (entry) {
        var item = el('div', { class: 'list-item' }, [
          el('div', { class: 'list-item-main' }, [
            el('div', { class: 'list-item-title', text: entry.biggest_event || entry.words_to_buddy || '（无正文）' }),
            el('div', { class: 'list-item-meta', text: entry.date + ' · ' + entry.emotion_label })
          ])
        ]);
        var del = el('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-label': '删除这条日记', text: '删除' });
        del.addEventListener('click', function () {
          API.deleteDiary(entry.id).then(loadDiaryList).catch(function (e) { toast(e.message, 'error'); });
        });
        item.appendChild(del);
        list.appendChild(item);
      });
    }).catch(function (error) { toast(error.message, 'error'); });
  }

  // ============================================================
  // 成就
  // ============================================================

  function renderAchievements() {
    API.achievements().then(function (data) {
      var grid = $('badge-grid');
      if (!grid) return;
      setText('achievements-summary', (data.unlocked || 0) + ' / ' + (data.total || 0));
      grid.innerHTML = '';
      (data.achievements || []).forEach(function (achievement) {
        grid.appendChild(el('div', { class: 'badge' + (achievement.unlocked ? ' unlocked' : '') }, [
          el('span', { class: 'badge-icon', 'aria-hidden': 'true', text: achievement.icon }),
          el('span', { class: 'badge-name', text: achievement.name }),
          el('span', { class: 'badge-desc', text: achievement.description })
        ]));
      });
      if (data.newly_unlocked && data.newly_unlocked.length) {
        toast('解锁新成就：' + data.newly_unlocked.map(function (a) { return a.name; }).join('、'), 'success');
      }
    }).catch(function (error) { toast(error.message, 'error'); });
  }

  // ============================================================
  // 设置
  // ============================================================

  function renderSettings() {
    API.me().then(function (data) {
      var user = data.user || {};
      setText('account-status', '已登录：' + (user.nickname || user.email || ''));
      var goal = $('setting-goal');
      if (goal && user.daily_goal_minutes) goal.value = user.daily_goal_minutes;
    }).catch(function () {
      setText('account-status', '未登录（登录后可保存个人设置）');
    });

    API.models().then(function (data) {
      var select = $('setting-model');
      if (select) {
        select.innerHTML = '';
        (data.models || []).forEach(function (model) {
          select.appendChild(el('option', { value: model.key, text: model.name }));
        });
      }
    }).catch(function () {});

    API.currentModel().then(function (data) {
      var model = data.model || {};
      setText('setting-model-current', '当前：' + (model.name || '默认模型'));
    }).catch(function () {
      setText('setting-model-current', '当前：默认模型');
    });
  }

  // ============================================================
  // 事件绑定
  // ============================================================

  function bindEvents() {
    var send = $('btn-send-buddy');
    if (send) send.addEventListener('click', sendBuddyMessage);

    var input = $('buddy-input');
    if (input) {
      input.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' && !event.shiftKey) {
          event.preventDefault();
          sendBuddyMessage();
        }
      });
    }

    var clear = $('btn-clear-chat');
    if (clear) clear.addEventListener('click', function () {
      var box = $('buddy-messages');
      if (box) box.innerHTML = '<div class="bubble bubble-buddy">我们重新开始聊吧~</div>';
    });

    var quick = $('btn-quick-start');
    if (quick) quick.addEventListener('click', function () { showSection('study'); });

    var start = $('btn-study-start');
    if (start) start.addEventListener('click', function () {
      API.studyStart('学习').then(function () {
        toast('开始学习啦', 'success');
        renderStudy();
      }).catch(function (e) { toast(e.message, 'error'); });
    });

    var stop = $('btn-study-stop');
    if (stop) stop.addEventListener('click', function () {
      API.studyStop('学习').then(function (data) {
        toast(data.message || '已记录', 'success');
        renderStudy();
      }).catch(function (e) { toast(e.message, 'error'); });
    });

    var addTask = $('btn-add-task');
    if (addTask) addTask.addEventListener('click', function () {
      var title = ($('task-title') || {}).value || '';
      if (!title.trim()) { toast('先写点任务内容吧'); return; }
      API.addTask({ title: title.trim() }).then(function () {
        $('task-title').value = '';
        renderTaskList();
      }).catch(function (e) { toast(e.message, 'error'); });
    });

    var saveDiary = $('btn-save-diary');
    if (saveDiary) saveDiary.addEventListener('click', function () {
      API.saveDiary({
        emotion_level: state.moodLevel,
        biggest_event: ($('diary-event') || {}).value || '',
        words_to_buddy: ($('diary-words') || {}).value || ''
      }).then(function (data) {
        toast('日记已保存', 'success');
        if (data.buddy_caring) appendBubble('buddy', data.buddy_caring);
        $('diary-event').value = '';
        $('diary-words').value = '';
        loadDiaryList();
      }).catch(function (e) { toast(e.message, 'error'); });
    });

    var saveGoal = $('btn-save-goal');
    if (saveGoal) saveGoal.addEventListener('click', function () {
      var minutes = parseInt(($('setting-goal') || {}).value, 10);
      API.updateMe({ daily_goal_minutes: minutes })
        .then(function () { toast('目标已保存', 'success'); })
        .catch(function (e) { toast(e.message, 'error'); });
    });

    var saveModel = $('btn-save-model');
    if (saveModel) saveModel.addEventListener('click', function () {
      var key = ($('setting-model') || {}).value;
      if (!key) return;
      API.selectModel(key)
        .then(function () { toast('模型已切换', 'success'); renderSettings(); })
        .catch(function (e) { toast(e.message, 'error'); });
    });

    var saveCustom = $('btn-save-custom');
    if (saveCustom) saveCustom.addEventListener('click', function () {
      API.saveCustomModel({
        base_url: ($('custom-base-url') || {}).value || '',
        model: ($('custom-model-name') || {}).value || '',
        api_key: ($('custom-api-key') || {}).value || ''
      }).then(function () { toast('自定义模型已保存', 'success'); renderSettings(); })
        .catch(function (e) { toast(e.message, 'error'); });
    });

    var testModel = $('btn-test-model');
    if (testModel) testModel.addEventListener('click', function () {
      testModel.disabled = true;
      API.testModel({})
        .then(function () { toast('连接成功', 'success'); })
        .catch(function (e) { toast(e.message, 'error'); })
        .then(function () { testModel.disabled = false; });
    });

    var changePassword = $('btn-change-password');
    if (changePassword) changePassword.addEventListener('click', function () {
      API.changePassword(($('old-password') || {}).value || '', ($('new-password') || {}).value || '')
        .then(function () {
          toast('密码已修改', 'success');
          $('old-password').value = '';
          $('new-password').value = '';
        })
        .catch(function (e) { toast(e.message, 'error'); });
    });
  }

  // ============================================================
  // 启动
  // ============================================================

  function boot() {
    bindEvents();
    showSection((window.location.hash || '#home').replace('#', '') || 'home');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(window, document);
