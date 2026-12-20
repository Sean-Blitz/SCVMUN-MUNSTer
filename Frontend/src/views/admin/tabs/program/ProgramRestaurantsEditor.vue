<template>
  <div class="section-card program-section-card">
    <div class="card-header-action">
      <h2>Nearby Restaurants</h2>
    </div>
    <p class="section-desc">
      The full-width list at the foot of the page. Each entry can have a name, a short
      paragraph and a Google Maps ping link that delegates can open to navigate themselves.
    </p>

    <div class="field-pair">
      <label class="field-label">Section heading</label>
      <input
        v-model="restaurants.title"
        class="text-input"
        type="text"
        aria-label="Restaurant section heading"
      />
    </div>

    <div class="program-restaurants">
      <div class="program-items-head">
        <h3>Restaurants ({{ restaurants.items.length }}/{{ maxItems }})</h3>
        <button
          class="btn-secondary"
          type="button"
          :disabled="restaurants.items.length >= maxItems"
          @click="addRestaurant"
        >
          + Add restaurant
        </button>
      </div>

      <p v-if="!restaurants.items.length" class="program-list-empty">
        No restaurants yet. Use the button above to add the first one.
      </p>

      <div
        v-for="(item, index) in restaurants.items"
        :key="index"
        class="program-restaurant-row"
      >
        <div class="program-restaurant-head">
          <div class="field-pair">
            <label class="field-label">Restaurant name</label>
            <input
              v-model="item.name"
              class="text-input"
              type="text"
              placeholder="e.g. The Corner Café"
              aria-label="Restaurant name"
            />
          </div>
          <button
            class="btn-copy btn-copy-danger"
            type="button"
            @click="removeRestaurant(index)"
          >
            Remove restaurant
          </button>
        </div>

        <div class="field-pair">
          <label class="field-label">Map ping URL (optional)</label>
          <input
            v-model="item.pingUrl"
            class="text-input"
            type="url"
            placeholder="https://maps.app.goo.gl/..."
            aria-label="Restaurant map ping URL"
          />
          <p class="program-field-hint">
            Paste a Google Maps share/ping link. It opens in the browser or the Maps app.
          </p>
        </div>

        <div class="field-pair">
          <label class="field-label">Description</label>
          <textarea
            v-model="item.description"
            class="text-input program-restaurant-description"
            rows="5"
            maxlength="5000"
            placeholder="A short paragraph about the food, the atmosphere and anything delegates should know."
            aria-label="Restaurant description"
          ></textarea>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  restaurants: { type: Object, required: true },
  maxItems: { type: Number, default: 50 }
})

const addRestaurant = () => {
  if (props.restaurants.items.length >= props.maxItems) return
  props.restaurants.items.push({ name: '', description: '', pingUrl: '' })
}

const removeRestaurant = (index) => {
  const restaurant = props.restaurants.items[index]
  const name = restaurant?.name || `Restaurant ${index + 1}`
  if (!window.confirm(`Remove ${name} from the nearby restaurants list?`)) return
  props.restaurants.items.splice(index, 1)
}
</script>

<style scoped>
.program-restaurants {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.program-items-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.program-items-head h3 {
  margin: 0;
}

.program-restaurant-row {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  border: 1px solid #e8f0f7;
  border-radius: 6px;
  background-color: #fbfdff;
}

.program-restaurant-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 10px;
}

.program-restaurant-head .field-pair {
  flex: 1;
}

.program-restaurant-description {
  min-height: 130px;
  resize: vertical;
}

.program-field-hint {
  margin: 2px 0 0;
  font-size: 0.85rem;
  line-height: 1.45;
  color: #5b6b7d;
}

.program-list-empty {
  margin: 0;
  padding: 12px;
  border: 1px dashed #cfe0ee;
  border-radius: 6px;
  color: #5b6b7d;
  font-size: 0.92rem;
  text-align: center;
}
</style>
