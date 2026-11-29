(() => {
  if (!window.Chart) return;
  Chart.defaults.font.family = "'Be Vietnam Pro', Arial, sans-serif";
  Chart.defaults.font.size = 9;
  Chart.defaults.color = '#a0aabb';
  const motion = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const revenue = JSON.parse(document.getElementById('adminRevenueData').textContent);
  const canvas = document.getElementById('adminRevenueChart');
  const gradient = canvas.getContext('2d').createLinearGradient(0, 0, 0, 230);
  gradient.addColorStop(0, '#ffb48a60'); gradient.addColorStop(1, '#fff3e600');
  new Chart(canvas, {
    type: 'line', data: {labels: revenue.labels, datasets: [{label: 'Giá trị món', data: revenue.values, borderColor: '#f39b6e', backgroundColor: gradient, fill: true, tension: .35, borderWidth: 2.5, pointRadius: revenue.labels.length <= 1 ? 4 : 0, pointHoverRadius: 5, pointBackgroundColor: '#f39b6e'}]},
    options: {responsive: true, maintainAspectRatio: false, animation: motion ? {duration: 500} : false, interaction: {intersect: false, mode: 'index'}, plugins: {legend: {display: false}, tooltip: {backgroundColor: '#26374d', padding: 11, displayColors: false, callbacks: {label: item => new Intl.NumberFormat('en-US').format(item.parsed.y) + 'đ'}}}, scales: {x: {grid: {display: false}, border: {display: false}, ticks: {maxTicksLimit: 8, maxRotation: 0}}, y: {beginAtZero: true, border: {display: false}, grid: {color: '#f0f3f8'}, ticks: {maxTicksLimit: 5, padding: 10, callback: value => new Intl.NumberFormat('vi-VN', {notation: 'compact', maximumFractionDigits: 1}).format(value)}}}}
  });
  const statuses = JSON.parse(document.getElementById('adminStatusData').textContent);
  document.querySelector('[data-order-processing]').textContent = statuses.values[1];
  new Chart(document.getElementById('adminOrderChart'), {type: 'doughnut', data: {labels: statuses.labels, datasets: [{data: statuses.values.some(value => value > 0) ? statuses.values : [0,0,1], backgroundColor: ['#72bb98', '#ffab78', '#e2e7ef'], borderColor: '#ffffff', borderWidth: 5, borderRadius: 4, hoverOffset: 3}]}, options: {responsive: true, maintainAspectRatio: false, cutout: '79%', animation: motion ? {duration: 500} : false, plugins: {legend: {display: false}, tooltip: {enabled: statuses.values.some(value => value > 0), backgroundColor: '#26374d', padding: 10, callbacks: {label: item => item.label + ': ' + item.parsed + ' đơn'}}}}});

  const money = value => new Intl.NumberFormat('en-US').format(value) + 'đ';
  const compact = value => new Intl.NumberFormat('vi-VN', {notation: 'compact', maximumFractionDigits: 1}).format(value);
  const readData = id => { const el = document.getElementById(id); return el ? JSON.parse(el.textContent) : null; };
  const baseOptions = (tooltipLabel, axisFormat) => ({responsive: true, maintainAspectRatio: false, animation: motion ? {duration: 500} : false,
    plugins: {legend: {display: false}, tooltip: {backgroundColor: '#26374d', padding: 10, callbacks: {label: tooltipLabel}}},
    scales: {x: {grid: {display: false}, border: {display: false}, ticks: {maxRotation: 0, autoSkip: true, maxTicksLimit: 12}},
      y: {beginAtZero: true, border: {display: false}, grid: {color: '#f0f3f8'}, ticks: {maxTicksLimit: 5, precision: 0, callback: axisFormat}}}});

  const monthly = readData('adminMonthlyData');
  if (monthly) new Chart(document.getElementById('adminMonthlyChart'), {type: 'bar', data: {labels: monthly.labels, datasets: [
    {label: 'Tiền món', data: monthly.food, backgroundColor: '#f39b6e', borderRadius: 4, maxBarThickness: 18},
    {label: 'Dịch vụ đầu bếp', data: monthly.chef, backgroundColor: '#a68cf0', borderRadius: 4, maxBarThickness: 18}]},
    options: baseOptions(item => item.dataset.label + ': ' + money(item.parsed.y), compact)});

  const customers = readData('adminCustomerData');
  if (customers) new Chart(document.getElementById('adminCustomerChart'), {type: 'line', data: {labels: customers.labels, datasets: [
    {label: 'Khách mới', data: customers.values, borderColor: '#5b8def', backgroundColor: '#5b8def22', fill: true, tension: .3, borderWidth: 2.5, pointRadius: 3}]},
    options: baseOptions(item => item.parsed.y + ' khách mới', value => value)});

  const top = readData('adminTopRestaurantData');
  if (top) {
    const options = baseOptions(item => money(item.parsed.x) + ' · ' + top.orders[item.dataIndex] + ' đơn', null);
    options.indexAxis = 'y';
    options.scales = {x: {beginAtZero: true, border: {display: false}, grid: {color: '#f0f3f8'}, ticks: {maxTicksLimit: 5, callback: compact}},
      y: {grid: {display: false}, border: {display: false}}};
    new Chart(document.getElementById('adminTopRestaurantChart'), {type: 'bar', data: {labels: top.labels.length ? top.labels : ['Chưa có đơn hoàn thành'],
      datasets: [{data: top.values.length ? top.values : [0], backgroundColor: '#72bb98', borderRadius: 4, maxBarThickness: 22}]}, options});
  }
})();
