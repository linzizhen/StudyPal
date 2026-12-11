/**
 * StudyPal API 调用层
 *
 * 约定：
 *  - 统一返回后端 JSON；HTTP 非 2xx 时抛出带后端 error 文本的 Error
 *  - Token 从 localStorage 读取，自动带上 Authorization 头
 */
(function (window) {
  'use strict';

  var BASE = '/api';

  function getToken() {
    try {
      return window.localStorage.getItem('studypal_token') || '';
    } catch (e) {
      return '';
    }
  }

  async function request(path, options) {
    options = options || {};
    var headers = { 'Content-Type': 'application/json' };
    var token = getToken();
    if (token) headers.Authorization = 'Bearer ' + token;

    var response = await fetch(BASE + path, {
      method: options.method || 'GET',
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined
    });

    var data = null;
    try {
      data = await response.json();
    } catch (e) {
      data = null;
    }

    if (!response.ok) {
      var message = (data && (data.error || data.message)) || ('请求失败（' + response.status + '）');
      var error = new Error(message);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data || {};
  }

  window.API = {
    // 账号
    register: function (email, password, nickname) {
      return request('/auth/register', { method: 'POST', body: { email: email, password: password, nickname: nickname } });
    },
    login: function (email, password) {
      return request('/auth/login', { method: 'POST', body: { email: email, password: password } });
    },
    me: function () { return request('/auth/me'); },
    updateMe: function (updates) { return request('/auth/me', { method: 'PUT', body: updates }); },
    changePassword: function (oldPassword, newPassword) {
      return request('/auth/password', { method: 'POST', body: { old_password: oldPassword, new_password: newPassword } });
    },

    // 搭子
    buddyRoles: function () { return request('/buddy/roles'); },
    buddyChat: function (buddyId, message) {
      return request('/buddy/chat', { method: 'POST', body: { buddy_id: buddyId, message: message } });
    },
    buddyLevel: function () { return request('/buddy/level'); },
    buddyMemory: function (keyword) {
      return request('/buddy/memory' + (keyword ? '?q=' + encodeURIComponent(keyword) : ''));
    },
    switchRole: function (roleId) {
      return request('/buddy/role/switch', { method: 'POST', body: { role_id: roleId } });
    },

    // 学习
    studyStart: function (subject) { return request('/study/start', { method: 'POST', body: { subject: subject || '学习' } }); },
    studyStop: function (subject) { return request('/study/stop', { method: 'POST', body: { subject: subject || '学习' } }); },
    studyStats: function () { return request('/study/stats'); },

    // 日记
    emotions: function () { return request('/diary/emotions'); },
    diaries: function (limit) { return request('/diary?limit=' + (limit || 30)); },
    saveDiary: function (entry) { return request('/diary', { method: 'POST', body: entry }); },
    deleteDiary: function (id) { return request('/diary/' + encodeURIComponent(id), { method: 'DELETE' }); },

    // 任务
    tasks: function (status) { return request('/tasks?status=' + (status || 'all')); },
    addTask: function (task) { return request('/tasks', { method: 'POST', body: task }); },
    completeTask: function (id) { return request('/tasks/' + encodeURIComponent(id) + '/complete', { method: 'POST' }); },
    deleteTask: function (id) { return request('/tasks/' + encodeURIComponent(id), { method: 'DELETE' }); },
    taskStats: function () { return request('/tasks/stats'); },

    // 成就
    achievements: function () { return request('/achievements'); },

    // AI
    models: function () { return request('/models'); },
    currentModel: function () { return request('/models/current'); },
    selectModel: function (key) { return request('/models/select', { method: 'POST', body: { model_key: key } }); },
    saveCustomModel: function (cfg) { return request('/models/custom', { method: 'POST', body: cfg }); },
    testModel: function (cfg) { return request('/models/test', { method: 'POST', body: cfg || {} }); },

    // 健康检查
    health: function () { return request('/health'); }
  };
})(window);
