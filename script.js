const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const toast = $(".toast");
let toastTimer;
function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

const sidebar = $(".sidebar");
$(".mobile-menu").addEventListener("click", () => sidebar.classList.toggle("open"));

$$('.nav-item[data-view]').forEach((button) => {
  button.addEventListener("click", () => {
    $$('.nav-item[data-view]').forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    sidebar.classList.remove("open");
    if (button.dataset.view === "review") openReviewQueue();
    else if (button.dataset.view !== "overview") showToast(`${button.textContent.trim()}模块已切换（演示）`);
  });
});

$$('.segmented button').forEach((button) => {
  button.addEventListener("click", () => {
    $$('.segmented button').forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    $$('.task-row').forEach((row) => {
      row.hidden = button.dataset.filter !== "all" && row.dataset.status !== button.dataset.filter;
    });
  });
});

$$('.task-row').forEach((row) => {
  row.addEventListener("click", () => {
    $$('.task-row').forEach((item) => item.classList.remove("selected"));
    row.classList.add("selected");
    showToast(`已打开：${$('.task-info strong', row).textContent}`);
  });
});

const modal = $('#gradingModal');
function openReview(item = $('.review-item')) {
  if (!item) return;
  const { student, score, confidence } = item.dataset;
  $('#modalStudent').textContent = student;
  $('#modalScore').textContent = score;
  $('#modalConfidence').textContent = confidence;
  $('#teacherScore').value = score;
  modal.showModal();
}

function openReviewQueue() {
  openReview($('.review-item'));
}

$$('.review-item').forEach((item) => item.addEventListener('click', () => openReview(item)));
$$('[data-open-review]').forEach((button) => button.addEventListener('click', openReviewQueue));

$('#confirmReview').addEventListener('click', (event) => {
  event.preventDefault();
  const score = Number($('#teacherScore').value);
  if (!Number.isFinite(score) || score < 0 || score > 10) {
    showToast('请输入 0–10 之间的分数');
    return;
  }
  modal.close();
  showToast(`复核完成，教师确认得分 ${score} / 10`);
});

const uploadModal = $('#uploadModal');
const uploadForm = $('#uploadForm');
let uploadStep = 1;

function setUploadStep(step) {
  uploadStep = step;
  $$('.upload-page').forEach((page) => page.classList.toggle('active', Number(page.dataset.step) === step));
  $$('.upload-steps span').forEach((item, index) => item.classList.toggle('active', index < step));
  $('#uploadBack').hidden = step === 1;
  $('#uploadNext').hidden = step === 3;
  $('#uploadSubmit').hidden = step !== 3;
}

function validateStep() {
  const page = $(`.upload-page[data-step="${uploadStep}"]`);
  const fields = $$('input[required], select[required]', page);
  return fields.every((field) => field.reportValidity());
}

function updateConfirmation() {
  const data = new FormData(uploadForm);
  $('#confirmExam').textContent = `${data.get('exam_name')} · ${data.get('total_score')} 分`;
  $('#confirmClass').textContent = `${data.get('subject')} · ${data.get('class_name')}`;
  $('#confirmPaper').textContent = $('#paperFile').files[0]?.name || '未选择';
  $('#confirmAnswer').textContent = $('#answerFile').files[0]?.name || '未选择';
  const count = $('#studentFiles').files.length;
  $('#confirmStudents').textContent = count ? `${count} 份答卷` : '未选择';
}

$('#newTaskButton').addEventListener('click', () => {
  uploadForm.reset();
  $$('.file-field').forEach((field) => field.classList.remove('has-file'));
  setUploadStep(1);
  uploadModal.showModal();
});
$('#closeUpload').addEventListener('click', () => uploadModal.close());
$('#uploadBack').addEventListener('click', () => setUploadStep(uploadStep - 1));
$('#uploadNext').addEventListener('click', () => {
  if (!validateStep()) return;
  if (uploadStep === 2) updateConfirmation();
  setUploadStep(uploadStep + 1);
});

$$('.file-field input').forEach((input) => {
  input.addEventListener('change', () => {
    const field = input.closest('.file-field');
    const label = $('small', field);
    const count = input.files.length;
    field.classList.toggle('has-file', count > 0);
    if (count) label.textContent = count === 1 ? `${input.files[0].name} · ${(input.files[0].size / 1024 / 1024).toFixed(2)} MB` : `已选择 ${count} 个文件`;
  });
});

uploadForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!$('#confirmConsent').checked) return $('#confirmConsent').reportValidity();
  const progress = $('.upload-progress');
  const submit = $('#uploadSubmit');
  progress.hidden = false;
  submit.disabled = true;
  try {
    const response = await fetch('/api/tasks', { method: 'POST', body: new FormData(uploadForm) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '上传失败');
    uploadModal.close();
    showToast(`任务创建成功：已接收 ${result.task.student_count} 份答卷`);
    prependUploadedTask(result.task);
  } catch (error) {
    showToast(error.message === 'Failed to fetch' ? '无法连接后端，请先运行 server.py' : error.message);
  } finally {
    progress.hidden = true;
    submit.disabled = false;
  }
});

function prependUploadedTask(task) {
  const row = document.createElement('button');
  row.className = 'task-row selected';
  row.dataset.status = 'running';
  row.dataset.task = task.id;
  row.innerHTML = `<div class="subject-icon bio">${task.subject.slice(0, 1)}</div><div class="task-info"><strong>${task.subject} · ${task.exam_name}</strong><span>${task.student_count} 份答卷 · 文件已解析</span></div><div class="task-status"><span class="status running">准备评分</span><small>0%</small></div><div class="mini-progress"><i style="width:0%"></i></div><span class="chevron">›</span>`;
  $$('.task-row').forEach((item) => item.classList.remove('selected'));
  $('.task-list').prepend(row);
  row.addEventListener('click', () => showToast(`任务 ${task.id} 已保存，可进入评分配置`));
}
$('#exportButton').addEventListener('click', () => showToast('成绩表正在生成，稍后将自动下载'));
$('#allTasksButton').addEventListener('click', () => showToast('已加载全部 8 个阅卷任务'));

$$('.rubric-list input').forEach((checkbox) => {
  checkbox.addEventListener('change', () => {
    const checked = $$('.rubric-list input:checked').length;
    const score = Math.min(10, checked * 2);
    $('#teacherScore').value = score;
  });
});
