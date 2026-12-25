<script>
  // Проста таблиця: columns = [{ title, number? }], вміст рядка задає сторінка.
  let { columns, rows, row } = $props();
</script>

<div class="table-wrap panel">
  <table>
    <thead><tr>{#each columns as column}<th class:number={column.number}>{column.title}</th>{/each}</tr></thead>
    <tbody>{#each rows as item}<tr>{@render row(item)}</tr>{/each}</tbody>
  </table>
</div>
