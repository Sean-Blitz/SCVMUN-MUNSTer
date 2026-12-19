<template>
  <div class="program-image-field">
    <div class="program-image-head">
      <span class="field-label">{{ label }}</span>
      <div class="program-image-actions">
        <button
          v-if="!image"
          class="btn-secondary"
          type="button"
          :disabled="uploading"
          @click="pickFile"
        >
          {{ uploading ? 'Uploading…' : 'Upload image' }}
        </button>
        <template v-else>
          <button
            class="btn-copy"
            type="button"
            :disabled="uploading"
            @click="pickFile"
          >
            {{ uploading ? 'Uploading…' : 'Replace image' }}
          </button>
          <button
            class="btn-copy btn-copy-danger"
            type="button"
            :disabled="removing"
            @click="removeImage"
          >
            {{ removing ? 'Deleting…' : 'Delete image' }}
          </button>
        </template>
      </div>
    </div>

    <input
      ref="fileInput"
      class="program-image-input"
      type="file"
      accept="image/jpeg,image/png,image/webp,image/gif"
      @change="onFileSelected"
    />

    <div v-if="image" class="program-image-preview">
      <img :src="apiAssetUrl(image.url)" :alt="image.alt || label" />
    </div>

    <div v-if="image" class="program-image-alt">
      <span class="field-label">Alt text (for screen readers)</span>
      <input
        class="text-input"
        type="text"
        :value="image.alt || ''"
        aria-label="Image alt text"
        @input="setAlt($event.target.value)"
      />
    </div>

    <p class="program-image-hint">{{ suggestion }}</p>
    <p v-if="image && !persisted" class="program-image-hint program-image-hint--pending">
      New upload — save the program to keep it.
    </p>
    <p v-else-if="image && persisted" class="program-image-hint">
      Removing this image takes effect when you save the program.
    </p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import { apiAssetUrl } from '@/utils/apiAsset'

const props = defineProps({
  image: { type: Object, default: null },
  label: { type: String, default: 'Image' },
  suggestion: {
    type: String,
    default: 'Suggested: 1600 × 900 px, JPG/PNG/WebP, up to 5 MB. Smaller images load faster on mobile.'
  },
  // True when the saved program already references this image. Removing a persisted image
  // is a local edit until Save; a brand-new upload can be deleted immediately.
  persisted: { type: Boolean, default: false }
})

const emit = defineEmits(['update:image'])
const toastStore = useToastStore()

const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']

const fileInput = ref(null)
const uploading = ref(false)
const removing = ref(false)

const pickFile = () => {
  fileInput.value?.click()
}

const onFileSelected = async (event) => {
  const file = event.target.files?.[0]
  // Reset the input so choosing the same file again still fires a change event.
  event.target.value = ''
  if (!file) return

  if (!ALLOWED_TYPES.includes(file.type)) {
    toastStore.showToast('Choose a JPG, PNG, WebP or GIF image.', 'error')
    return
  }
  if (file.size > MAX_IMAGE_BYTES) {
    toastStore.showToast('The image is larger than 5 MB.', 'error')
    return
  }

  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('image', file)
    const response = await apiClient.post('/admin/program/images', formData)
    // Keep the alt text already typed for this slot when replacing an image.
    emit('update:image', { ...response.data, alt: props.image?.alt || '' })
    toastStore.showToast('Image uploaded.', 'success')
  } catch {
    // The global interceptor shows the backend's message.
  } finally {
    uploading.value = false
  }
}

const removeImage = async () => {
  if (!props.image) return

  const message = props.persisted
    ? 'Remove this image? Save the program to delete it from the page.'
    : 'Delete this uploaded image?'
  if (!window.confirm(message)) return

  if (props.persisted || !props.image.id) {
    // A persisted image stays on disk until the program is saved without it.
    emit('update:image', null)
    return
  }

  removing.value = true
  try {
    await apiClient.delete(`/admin/program/images/${props.image.id}`)
    emit('update:image', null)
  } catch {
    // The global interceptor shows the backend's message.
  } finally {
    removing.value = false
  }
}

const setAlt = (value) => {
  if (!props.image) return
  emit('update:image', { ...props.image, alt: value })
}
</script>

<style scoped>
.program-image-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 12px;
  border: 1px solid #e8f0f7;
  border-radius: 6px;
  background-color: #fbfdff;
}

.program-image-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.program-image-head .field-label {
  margin: 0;
}

.program-image-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.program-image-input {
  display: none;
}

.program-image-preview {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 96px;
  overflow: hidden;
  border: 1px dashed #cfe0ee;
  border-radius: 6px;
  background-color: #f5fafd;
}

.program-image-preview img {
  display: block;
  width: auto;
  max-width: 100%;
  height: auto;
  max-height: 260px;
  object-fit: contain;
}

.program-image-alt {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.program-image-hint {
  margin: 0;
  font-size: 0.85rem;
  line-height: 1.5;
  color: #5b6b7d;
}

.program-image-hint--pending {
  color: #0369a1;
}
</style>
