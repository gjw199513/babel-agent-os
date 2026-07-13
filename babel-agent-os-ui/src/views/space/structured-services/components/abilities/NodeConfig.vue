<template>
  <div class="bg-gray-50 flex flex-col min-h-full h-auto">
    <!-- 顶部标题 -->
    <div class="flex items-center h-16 border-b p-4 gap-4">
      <div class="text-lg text-gray-700">节点配置</div>
      <!-- 工作流显示 - 可点击跳转 -->
      <div class="flex items-center">
        <span class="text-sm text-gray-600 mr-2">关联工作流:</span>
        <a v-if="assistantConfig.workflow_id" :href="`/space/workflows/${assistantConfig.workflow_id}`"
          class="workflow-link flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 rounded-lg border border-blue-200 hover:bg-blue-100 transition-colors"
          target="_blank">
          <icon-code-block class="text-blue-500" :size="16" />
          <span class="text-sm font-medium text-blue-600">{{ workflowName }}</span>
          <icon-link class="text-blue-400" :size="14" />
        </a>
        <span v-else class="text-sm px-3 py-1.5 bg-gray-100 rounded-lg text-gray-400 border border-gray-200">
          未选择工作流
        </span>
      </div>

      <!-- 移除发布按钮 -->
      <div class="flex items-center gap-2 ml-auto">
        <!-- 此处移除了发布和取消发布按钮 -->
      </div>
    </div>

    <!-- 错误提示区域 -->
    <a-alert v-if="validationErrors.length > 0" type="error" class="mx-4 mt-4">
      <template #icon>
        <icon-exclamation-circle />
      </template>
      <template #title>
        <div class="flex items-center justify-between">
          <span>工作流节点验证错误</span>
          <div class="flex items-center gap-2">
            <a-button v-if="lastValidConfig" type="outline" size="mini" status="warning" @click="restoreLastValidConfig"
              class="ml-2">
              <icon-history />
              恢复上次有效配置
            </a-button>
            <a-button v-if="hasFixableErrors" type="primary" size="mini" status="success" @click="fixAllErrors"
              class="ml-2">
              <icon-check />
              一键修复所有问题
            </a-button>
          </div>
        </div>
      </template>
      <template #content>
        <div class="text-sm">
          <p>以下错误可能导致工作流保存失败或配置丢失:</p>
          <ul class="pl-4 mt-1 list-disc">
            <li v-for="(error, idx) in validationErrors" :key="idx" class="mt-1">
              {{ error.message }}
              <a-button v-if="error.fixable" type="text" size="mini" status="success" @click="fixValidationError(error)"
                class="ml-2">
                <icon-check />
                自动修复
              </a-button>
            </li>
          </ul>
          <div class="mt-3 text-orange-500 flex items-center">
            <icon-info-circle class="mr-1" />
            提示: 修复这些问题可以防止配置丢失，系统会自动保存您的更改
          </div>
        </div>
      </template>
    </a-alert>

    <!-- 底部节点区域 -->
    <div class="flex flex-col overflow-auto" :class="[
      validationErrors.length > 0 ? 'min-h-[calc(100vh-200px)]' : 'min-h-[calc(100vh-100px)]',
    ]">
      <!-- 加载状态 -->
      <div v-if="workflowLoading" class="flex justify-center items-center p-4">
        <a-spin />
      </div>

      <!-- 未选择工作流 -->
      <div v-else-if="!assistantConfig.workflow_id" class="p-4 text-center text-gray-500">
        请先选择关联工作流
      </div>

      <!-- 工作流数据显示 -->
      <div v-else class="pb-8">
        <!-- 开始节点配置 -->
        <div class="border-b py-4">
          <div class="flex flex-col px-4">
            <!-- 简化标题 -->
            <div class="flex items-center mb-2">
              <div class="text-sm text-gray-600">输入字段配置</div>
              <a-tooltip content="可拖动参数调整顺序">
                <icon-question-circle class="ml-1 text-gray-400" />
              </a-tooltip>
            </div>

            <!-- 无字段时的提示 -->
            <a-empty v-if="displayInputs.length === 0" description="未定义输入字段" />

            <!-- 有字段时的显示 - 优化版 -->
            <div v-else class="flex flex-col gap-2">
              <div v-for="(input, idx) in displayInputs" :key="input.name" class="bg-gray-50 rounded-lg p-3"
                @dragover="onDragOver" @drop="onDrop(idx)">
                <!-- 字段标题行 - 合并为一行 -->
                <div class="flex items-center gap-2">
                  <!-- 限制只有图标可拖拽 -->
                  <div
                    :draggable="!input.name.includes('.')"
                    @dragstart="!input.name.includes('.') && onDragStart(idx, $event)"
                    @dragend="onDragEnd"
                    :class="input.name.includes('.') ? 'cursor-default opacity-40' : 'cursor-move'"
                  >
                    <icon-drag-dot-vertical :size="16" class="text-gray-400" />
                  </div>

                  <!-- 字段名和类型 -->
                  <div class="flex items-center">
                    <div v-if="input.type === 'string'" class="mr-1">
                      <icon-font-colors :size="16" class="text-blue-500" />
                    </div>
                    <div v-else-if="input.type.includes('file')" class="mr-1">
                      <icon-file :size="16" class="text-green-500" />
                    </div>
                    <div v-else-if="input.type.includes('list')" class="mr-1">
                      <icon-unordered-list :size="16" class="text-orange-500" />
                    </div>
                    <div v-else-if="input.type === 'boolean'" class="mr-1">
                      <icon-swap :size="16" class="text-purple-500" />
                    </div>
                    <div v-else class="mr-1">
                      <icon-code-block :size="16" class="text-gray-500" />
                    </div>
                    <div class="font-medium text-gray-700">{{ input.name }}</div>
                  </div>

                  <!-- 类型和必填标签 -->
                  <div class="flex items-center">
                    <a-tag size="small" :color="getTypeColor(input.type)">{{ input.type }}</a-tag>
                    <a-tag v-if="input.required" color="red" size="small" class="ml-1">必填项
                    </a-tag>
                    <a-checkbox v-else v-model="getInputConfig(input.name).required" class="ml-2 text-xs">
                      表单必填项
                    </a-checkbox>
                  </div>
                </div>

                <!-- UI配置区 -->
                <div class="border-t pt-2 mt-2">
                  <div class="grid grid-cols-1 gap-2">
                    <!-- 组件类型选择 -->
                    <div class="flex items-center gap-2">
                      <span class="text-xs text-gray-600 w-20">组件类型</span>
                      <a-select size="small" v-model="getInputConfig(input.name).componentType" class="flex-1"
                        placeholder="请选择组件类型">
                        <!-- 基于类型展示可选的组件类型 -->
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="text">文本输入框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="textarea">多行文本框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="select">下拉选择框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="email">邮箱输入框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="phone">电话输入框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="url">URL输入框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'string'" value="password">密码输入框
                        </a-option>
                        <a-option v-if="['string', 'text'].includes(input.type.toLowerCase())" value="regex">正则文本框
                        </a-option>
                        <a-option v-if="['string', 'text'].includes(input.type.toLowerCase())" value="code">代码输入框
                        </a-option>

                        <a-option v-if="['int', 'float'].includes(input.type.toLowerCase())" value="number">数字输入框
                        </a-option>

                        <a-option v-if="input.type.toLowerCase() === 'boolean'" value="select">下拉选择框
                        </a-option>

                        <a-option v-if="input.type.toLowerCase() === 'date'" value="date">日期选择器
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'datetime'" value="datetime">日期时间选择器
                        </a-option>

                        <a-option v-if="
                          input.type.toLowerCase() === 'file' ||
                          input.type.toLowerCase().includes('list[file]')
                        " value="upload">文件上传
                        </a-option>

                        <a-option v-if="input.type.toLowerCase() === 'list[string]'" value="input-tag">输入标签
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'list[string]'" value="multiselect">多选下拉框
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'list[boolean]'" value="input-tag">输入标签
                        </a-option>
                        <a-option v-if="input.type.toLowerCase() === 'list[boolean]'" value="multiselect">多选下拉框
                        </a-option>

                        <a-option v-if="
                          input.type.toLowerCase().startsWith('list[') &&
                          input.type.toLowerCase() !== 'list[string]' &&
                          input.type.toLowerCase() !== 'list[boolean]' &&
                          !input.type.toLowerCase().includes('list[file]')
                        " value="input-tag">输入标签
                        </a-option>
                        <a-option v-if="
                          input.type.toLowerCase().startsWith('list[') &&
                          input.type.toLowerCase() !== 'list[string]' &&
                          input.type.toLowerCase() !== 'list[boolean]' &&
                          !input.type.toLowerCase().includes('list[file]')
                        " value="multiselect">多选下拉框
                        </a-option>
                      </a-select>
                    </div>

                    <!-- 文本校验设置 -->
                    <div class="flex items-start gap-2" v-if="isTextValidationComponent(getInputConfig(input.name).componentType)">
                      <span class="text-xs text-gray-600 w-20 mt-2">校验规则</span>
                      <div class="flex flex-col gap-2 flex-1">
                        <a-select size="small" v-model="getInputConfig(input.name).validationType" placeholder="请选择校验规则">
                          <a-option value="none">不校验</a-option>
                          <a-option value="email">邮箱</a-option>
                          <a-option value="phone">电话号</a-option>
                          <a-option value="url">URL</a-option>
                          <a-option value="password">密码非空</a-option>
                          <a-option value="regex">自定义正则</a-option>
                        </a-select>
                        <a-input v-if="getInputConfig(input.name).validationType === 'regex' || getInputConfig(input.name).componentType === 'regex'"
                          size="small" v-model="getInputConfig(input.name).validationPattern"
                          placeholder="例如: ^[\\w.-]+@gmail\\.com$" />
                        <a-input v-if="getInputConfig(input.name).validationType === 'regex' || getInputConfig(input.name).componentType === 'regex'"
                          size="small" v-model="getInputConfig(input.name).validationMessage"
                          placeholder="校验失败提示，例如：请输入 Gmail 邮箱" />
                      </div>
                    </div>

                    <!-- 代码输入设置 -->
                    <div class="flex items-start gap-2" v-if="getInputConfig(input.name).componentType === 'code'">
                      <span class="text-xs text-gray-600 w-20 mt-2">代码语言</span>
                      <div class="flex flex-col gap-2 flex-1">
                        <a-select size="small" v-model="getInputConfig(input.name).codeLanguage" placeholder="默认语言">
                          <a-option v-for="language in defaultCodeLanguages" :key="language" :value="language">
                            {{ language }}
                          </a-option>
                        </a-select>
                        <a-input-tag size="small" v-model="getInputConfig(input.name).codeLanguages" allow-clear
                          placeholder="允许的语言，输入后按 Enter，可自定义小众语言" />
                      </div>
                    </div>

                    <!-- 为浮点数输入添加精度设置 -->
                    <div class="flex items-center gap-2" v-if="
                      ['number', 'input-tag'].includes(
                        getInputConfig(input.name).componentType,
                      ) &&
                      (input.type.toLowerCase() === 'float' ||
                        (input.type.toLowerCase().includes('list[float]') &&
                          getInputConfig(input.name).inputType === 'float'))
                    ">
                      <span class="text-xs text-gray-600 w-20">数字精度</span>
                      <a-input-number v-model="getInputConfig(input.name).precision" size="small" :min="0" :max="10"
                        :default-value="2" :step="1" class="w-16" />
                      <span class="text-xs text-gray-500 ml-2">小数位数</span>
                    </div>

                    <!-- 为数字类型添加范围设置 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'number'">
                      <span class="text-xs text-gray-600 w-20">数值范围</span>
                      <div class="flex items-center gap-2 flex-1">
                        <span class="text-xs text-gray-500">最小值:</span>
                        <a-input-number v-model="getInputConfig(input.name).min" size="small" class="w-20" />
                        <span class="text-xs text-gray-500 ml-2">最大值:</span>
                        <a-input-number v-model="getInputConfig(input.name).max" size="small" class="w-20" />
                      </div>
                    </div>

                    <!-- 为数字类型添加步长设置 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'number'">
                      <span class="text-xs text-gray-600 w-20">步长</span>
                      <a-input-number v-model="getInputConfig(input.name).step" size="small" :min="0.001" :precision="3"
                        :default-value="input.type.toLowerCase() === 'int' ? 1 : 0.1" class="w-20" />
                    </div>

                    <!-- 布尔值选择框的特殊处理 -->
                    <div class="flex items-start gap-2" v-if="
                      ['select', 'multiselect'].includes(getInputConfig(input.name).componentType) &&
                      (input.type.toLowerCase() === 'boolean' ||
                        input.type.toLowerCase().includes('list[boolean]'))
                    ">
                      <span class="text-xs text-gray-600 w-20 mt-2">选项设置</span>
                      <div class="flex flex-col gap-2 flex-1">
                        <div class="text-xs text-gray-500">
                          布尔值类型，选项固定为 True 和 False，不可修改
                        </div>

                        <!-- 显示固定选项 -->
                        <div class="flex items-center gap-1 border border-gray-100 rounded p-2 bg-gray-50">
                          <span class="text-xs px-2 py-1 bg-blue-50 rounded border border-blue-100">True</span>
                          <span class="text-xs px-2 py-1 bg-gray-50 rounded border border-gray-100">False</span>
                        </div>

                        <!-- 是否多选 -->
                        <div class="flex items-center mt-2" v-if="input.type.toLowerCase().includes('list')">
                          <a-checkbox disabled checked>
                            <span class="text-xs">允许多选 (列表类型默认启用)</span>
                          </a-checkbox>
                        </div>
                      </div>
                    </div>

                    <!-- 字段标签 -->
                    <div class="flex items-center gap-2">
                      <span class="text-xs text-gray-600 w-20">字段标签</span>
                      <a-input size="small" v-model="getInputConfig(input.name).label" class="flex-1"
                        placeholder="请输入字段标签" />
                    </div>

                    <!-- 占位文本 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType !== 'upload'">
                      <span class="text-xs text-gray-600 w-20">占位文本</span>
                      <a-input size="small" v-model="getInputConfig(input.name).placeholder" class="flex-1"
                        placeholder="请输入占位文本" />
                    </div>

                    <!-- 宽度设置 (所有文本类型) -->
                    <div class="flex items-center gap-2" v-if="
                      ['text', 'textarea', 'select', 'multiselect', 'email', 'phone', 'url', 'password', 'regex', 'code'].includes(
                        getInputConfig(input.name).componentType,
                      )
                    ">
                      <span class="text-xs text-gray-600 w-20">宽度</span>
                      <div class="flex items-center flex-1">
                        <a-slider v-model="getInputConfig(input.name).width" :min="4" :max="24" :step="1"
                          :default-value="24" :show-ticks="false" class="flex-1 mr-2" />
                        <a-input-number v-model="getInputConfig(input.name).width" size="small" :min="4" :max="24"
                          :default-value="24" :step="1" class="w-16" />
                      </div>
                    </div>

                    <!-- 日期选择器的宽度设置 -->
                    <div class="flex items-center gap-2"
                      v-if="['date', 'datetime'].includes(getInputConfig(input.name).componentType)">
                      <span class="text-xs text-gray-600 w-20">宽度</span>
                      <div class="flex items-center flex-1">
                        <a-slider v-model="getInputConfig(input.name).width" :min="4" :max="24" :step="1"
                          :default-value="24" :show-ticks="false" class="flex-1 mr-2" />
                        <a-input-number v-model="getInputConfig(input.name).width" size="small" :min="4" :max="24"
                          :default-value="24" :step="1" class="w-16" />
                      </div>
                    </div>

                    <!-- 多行文本框行数设置 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'textarea'">
                      <span class="text-xs text-gray-600 w-20">行数设置</span>
                      <div class="flex items-center gap-2 flex-1">
                        <span class="text-xs text-gray-500">最小行数:</span>
                        <a-input-number v-model="getInputConfig(input.name).minRows" size="small" :min="1" :max="10"
                          :default-value="3" :step="1" class="w-16" />
                        <span class="text-xs text-gray-500 ml-2">最大行数:</span>
                        <a-input-number v-model="getInputConfig(input.name).maxRows" size="small" :min="1" :max="20"
                          :default-value="6" :step="1" class="w-16" />
                      </div>
                    </div>

                    <!-- 下拉选择框选项设置 -->
                    <div class="flex items-start gap-2" v-if="
                      ['select', 'multiselect'].includes(getInputConfig(input.name).componentType) &&
                      !(
                        input.type.toLowerCase() === 'boolean' ||
                        input.type.toLowerCase().includes('list[boolean]')
                      )
                    ">
                      <span class="text-xs text-gray-600 w-20 mt-2">选项设置</span>
                      <div class="flex flex-col gap-2 flex-1">
                        <!-- 选项列表 -->
                        <a-space direction="vertical" fill class="w-full">
                          <div v-for="(option, optIdx) in getInputConfig(input.name).options || []" :key="optIdx"
                            class="flex items-center gap-1">
                            <a-input v-model="(getInputConfig(input.name).options || [])[optIdx]" size="small"
                              placeholder="选项文本" class="flex-1" />
                            <a-button type="text" status="danger" size="mini" @click="removeOption(input.name, optIdx)">
                              <icon-delete />
                            </a-button>
                          </div>
                        </a-space>

                        <!-- 添加新选项按钮 -->
                        <a-button type="dashed" size="small" class="w-full mt-1" @click="addOption(input.name)">
                          <icon-plus />
                          添加选项
                        </a-button>

                        <!-- 选项为空时的警告提示 -->
                        <div v-if="getInputConfig(input.name)?.options?.length === 0"
                          class="flex items-center gap-1 text-xs text-orange-500 mt-1">
                          <icon-exclamation-circle class="mr-1" />
                          请添加至少一个选项，否则下拉框将无法正常使用
                        </div>

                        <!-- 是否多选 - 只有列表类型才能多选 -->
                        <div class="flex items-center mt-2">
                          <a-checkbox v-model="getInputConfig(input.name).multiple"
                            :disabled="!input.type.toLowerCase().includes('list')">
                            <span class="text-xs">允许多选</span>
                          </a-checkbox>
                          <a-tooltip content="只有列表类型支持多选" v-if="!input.type.toLowerCase().includes('list')">
                            <icon-info-circle class="ml-1 text-gray-400" />
                          </a-tooltip>
                        </div>
                      </div>
                    </div>

                    <!-- 上传组件配置提示 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'upload'">
                      <span class="text-xs text-gray-600 w-20">上传组件</span>
                      <div class="flex-1 text-xs text-gray-500">
                        已配置文件上传组件，将在表单预览中显示
                      </div>
                    </div>

                    <!-- 文件类型配置 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'upload'">
                      <span class="text-xs text-gray-600 w-20">文件类型</span>
                      <a-input-tag size="small" v-model="fileTypesArray[input.name]" class="flex-1" allow-clear
                        placeholder="输入文件类型后按Enter (例如: .pdf)" @change="updateFileTypes(input.name)" />
                    </div>

                    <!-- 文件类型警告提示 -->
                    <div class="flex items-center gap-2 text-xs text-orange-500 ml-20" v-if="
                      getInputConfig(input.name).componentType === 'upload' &&
                      (!fileTypesArray[input.name] || fileTypesArray[input.name].length === 0)
                    ">
                      请添加至少一种文件类型，否则用户将无法上传文件
                    </div>

                    <!-- 文件类型分组快速选择 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'upload'">
                      <span class="text-xs text-gray-600 w-20">分组添加</span>
                      <div class="flex flex-wrap gap-1">
                        <a-dropdown position="bottom">
                          <a-button size="mini">文档类型
                            <icon-down />
                          </a-button>
                          <template #content>
                            <a-doption @click="addFileType(input.name, '.pdf')">PDF (.pdf)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.doc,.docx')">Word (.doc, .docx)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.xls,.xlsx')">Excel (.xls, .xlsx)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.ppt,.pptx')">PowerPoint (.ppt, .pptx)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.txt')">纯文本 (.txt)
                            </a-doption>
                            <a-doption @click="
                              addFileType(input.name, '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx')
                              ">所有办公文档
                            </a-doption>
                          </template>
                        </a-dropdown>

                        <a-dropdown position="bottom">
                          <a-button size="mini">图片类型
                            <icon-down />
                          </a-button>
                          <template #content>
                            <a-doption @click="addFileType(input.name, '.jpg,.jpeg')">JPEG (.jpg, .jpeg)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.png')">PNG (.png)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.gif')">GIF (.gif)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.webp')">WebP (.webp)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.svg')">SVG (.svg)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.jpg,.jpeg,.png,.gif,.webp,.svg')">所有图片格式
                            </a-doption>
                          </template>
                        </a-dropdown>

                        <a-dropdown position="bottom">
                          <a-button size="mini">多媒体
                            <icon-down />
                          </a-button>
                          <template #content>
                            <a-doption @click="addFileType(input.name, '.mp4')">MP4 (.mp4)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.mp3')">MP3 (.mp3)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.wav')">WAV (.wav)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.mov')">MOV (.mov)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.mp4,.mov,.avi,.mkv')">所有视频格式
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.mp3,.wav,.ogg,.flac')">所有音频格式
                            </a-doption>
                          </template>
                        </a-dropdown>

                        <a-dropdown position="bottom">
                          <a-button size="mini">代码/数据
                            <icon-down />
                          </a-button>
                          <template #content>
                            <a-doption @click="addFileType(input.name, '.json')">JSON (.json)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.csv')">CSV (.csv)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.xml')">XML (.xml)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.html')">HTML (.html)
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.js,.ts')">JavaScript/TypeScript
                            </a-doption>
                            <a-doption @click="addFileType(input.name, '.py')">Python (.py)
                            </a-doption>
                          </template>
                        </a-dropdown>

                        <a-button size="mini" type="outline" status="success" @click="
                          addFileType(
                            input.name,
                            '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.jpeg,.png,.txt',
                          )
                          ">
                          添加常用全部
                        </a-button>

                        <a-button size="mini" type="outline" status="warning"
                          @click="((fileTypesArray[input.name] = []), updateFileTypes(input.name))">
                          清空
                        </a-button>
                      </div>
                    </div>

                    <!-- 是否支持多选 -->
                    <div class="flex items-center gap-2" v-if="getInputConfig(input.name).componentType === 'upload'">
                      <span class="text-xs text-gray-600 w-20">支持多文件</span>
                      <a-switch v-model="getInputConfig(input.name).multiple" :default-checked="false" size="small" />
                    </div>

                    <!-- 标签设置部分 - 简化为自动类型检测 -->
                    <div class="flex items-start gap-2" v-if="getInputConfig(input.name).componentType === 'input-tag'">
                      <span class="text-xs text-gray-600 w-20 mt-2">标签设置</span>
                      <div class="flex flex-col gap-2 flex-1">
                        <!-- 类型自动识别提示 -->
                        <div v-if="input.type.toLowerCase().includes('list[int]')" class="text-xs text-blue-500">
                          <icon-info-circle class="mr-1" />
                          整数列表类型，输入时将自动检查并只允许整数值
                        </div>
                        <div v-else-if="input.type.toLowerCase().includes('list[float]')" class="text-xs text-blue-500">
                          <icon-info-circle class="mr-1" />
                          浮点数列表类型，输入时将自动检查并只允许数字值
                        </div>
                        <div v-else class="text-xs text-gray-500">
                          <icon-info-circle class="mr-1" />
                          文本列表类型，可输入任意文本
                        </div>

                        <!-- 精度设置 (仅当类型为float时显示) -->
                        <div class="flex items-center gap-2" v-if="input.type.toLowerCase().includes('list[float]')">
                          <span class="text-xs text-gray-500">小数精度:</span>
                          <a-input-number v-model="getInputConfig(input.name).precision" size="small" :min="0" :max="10"
                            :default-value="2" :step="1" class="w-16" />
                          <span class="text-xs text-gray-400">位小数</span>
                        </div>

                        <!-- 提示信息 -->
                        <div class="text-xs text-gray-500 mt-1">
                          <span v-if="input.type.toLowerCase().includes('list[int]')">
                            <icon-info-circle class="mr-1 text-blue-500" />按Enter键添加整数值
                          </span>
                          <span v-else-if="input.type.toLowerCase().includes('list[float]')">
                            <icon-info-circle class="mr-1 text-blue-500" />按Enter键添加数字，小数部分将保留
                            {{ getInputConfig(input.name).precision || 2 }} 位
                          </span>
                          <span v-else>
                            <icon-info-circle class="mr-1 text-gray-400" />按Enter键添加标签
                          </span>
                        </div>

                        <!-- 添加清除不符合类型的值选项 -->
                        <div v-if="inputIsValid(input) && hasInvalidValues(input)" class="flex items-center gap-2 mt-2">
                          <a-button size="mini" status="warning" @click="removeInvalidTagsForInput(input)">
                            <icon-delete class="mr-1" />
                            清除不符合类型的值
                          </a-button>
                          <span class="text-xs text-gray-500">将移除所有不符合当前类型的标签值</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 结束节点配置 -->
        <div class="border-b py-4">
          <div class="flex flex-col px-4">
            <div class="flex items-center mb-2">
              <div class="text-sm text-gray-600">输出字段配置</div>
              <a-tooltip content="配置大模型最终输出内容的展示方式">
                <icon-question-circle class="ml-1 text-gray-400" />
              </a-tooltip>
            </div>

            <a-empty v-if="!endNode?.outputs || endNode.outputs.length === 0" description="未定义输出字段" />

            <div v-else class="flex flex-col gap-3">
              <div v-for="(output, idx) in endNode.outputs" :key="idx" class="bg-white rounded-lg p-3 border">
                <div class="flex items-center gap-2 mb-2">
                  <icon-export :size="16" class="text-green-500" />
                  <div class="font-medium text-gray-700">{{ output.name }}</div>
                  <a-tag size="small" :color="getTypeColor(output.type)">{{ output.type }}</a-tag>
                </div>

                <div class="grid grid-cols-1 gap-3 border-t pt-3">
                  <!-- 显示格式选择 -->
                  <div class="flex items-center gap-2">
                    <span class="text-xs text-gray-600 w-24">显示格式</span>
                    <a-select size="small" v-model="getOutputConfig(output.name).displayFormat" class="flex-1"
                      placeholder="请选择显示格式" @change="onDisplayFormatChange(output.name)">
                      <a-option value="text">纯文本</a-option>
                      <a-option value="markdown">Markdown</a-option>
                      <a-option value="html">HTML</a-option>
                      <a-option value="json">JSON</a-option>
                      <a-option value="code">代码片段</a-option>
                      <a-option value="mermaid">Mermaid图表</a-option>
                      <a-option value="image">图片</a-option>
                      <a-option value="video">视频</a-option>
                      <a-option value="file">文件</a-option>
                      <a-option value="document">文档预览</a-option>
                    </a-select>
                  </div>

                  <!-- 语法高亮 (根据显示格式自动控制或可选) -->
                  <div class="flex items-center gap-2">
                    <span class="text-xs text-gray-600 w-24">语法高亮</span>
                    <a-switch size="small" v-model="getOutputConfig(output.name).syntax_highlight"
                      :disabled="!isSyntaxHighlightable(getOutputConfig(output.name).displayFormat)" />
                    <span class="text-xs text-gray-400 ml-1"> (自动根据格式启用/禁用) </span>
                  </div>

                  <!-- 显示复制按钮 -->
                  <div class="flex items-center gap-2">
                    <span class="text-xs text-gray-600 w-24">显示复制按钮</span>
                    <a-checkbox v-model="getOutputConfig(output.name).auto_copy" />
                  </div>

                  <!-- 日期时间格式配置 -->
                  <template v-if="['date', 'datetime'].includes(output.type.toLowerCase())">
                    <div class="mt-2 border-t pt-2">
                      <div class="text-xs text-gray-700 font-medium mb-2">日期时间格式</div>
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">输出格式</span>
                        <a-select
                          size="small"
                          :model-value="output.type.toLowerCase() === 'date' ? getOutputConfig(output.name).dateFormat : getOutputConfig(output.name).datetimeFormat"
                          class="flex-1"
                          placeholder="请选择或输入格式"
                          allow-create
                          @change="(value) => setOutputDateFormat(output.name, output.type, String(value || ''))"
                        >
                          <a-option value="YYYY-MM-DD">2026-07-09</a-option>
                          <a-option value="YYYY/MM/DD">2026/07/09</a-option>
                          <a-option value="YYYY年MM月DD日">2026年07月09日</a-option>
                          <a-option value="YYYY-MM-DD HH:mm:ss">2026-07-09 10:30:00</a-option>
                          <a-option value="YYYY/MM/DD HH:mm">2026/07/09 10:30</a-option>
                        </a-select>
                      </div>
                    </div>
                  </template>

                  <!-- HTML特有的配置项，只在显示格式为HTML时显示 -->
                  <template v-if="getOutputConfig(output.name).displayFormat === 'html'">
                    <div class="mt-2 border-t pt-2">
                      <div class="text-xs text-gray-700 font-medium mb-2">HTML特有配置</div>

                      <!-- 复制HTML按钮 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">复制HTML按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).html_show_copy_button" />
                        <span class="text-xs text-blue-500 ml-1">
                          <icon-copy class="mr-1" />复制HTML
                        </span>
                      </div>

                      <!-- 下载HTML按钮 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">下载HTML按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).html_show_download_button" />
                        <span class="text-xs text-green-500 ml-1">
                          <icon-download class="mr-1" />下载HTML
                        </span>
                      </div>

                      <!-- 导出图片按钮 -->
                      <div class="flex items-center gap-2">
                        <span class="text-xs text-gray-600 w-24">导出图片按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).html_show_export_image_button" />
                        <span class="text-xs text-orange-500 ml-1">
                          <icon-image class="mr-1" />导出图片
                        </span>
                      </div>
                    </div>
                  </template>

                  <!-- Mermaid特有的配置项，只在显示格式为Mermaid时显示 -->
                  <template v-if="getOutputConfig(output.name).displayFormat === 'mermaid'">
                    <div class="mt-2 border-t pt-2">
                      <div class="text-xs text-gray-700 font-medium mb-2">Mermaid图表配置</div>

                      <!-- 主题选择 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">图表主题</span>
                        <a-select size="small" v-model="getOutputConfig(output.name).mermaid_theme" class="flex-1"
                          placeholder="请选择主题">
                          <a-option value="default">默认主题</a-option>
                          <a-option value="dark">暗色主题</a-option>
                          <a-option value="forest">森林主题</a-option>
                          <a-option value="neutral">中性主题</a-option>
                        </a-select>
                      </div>

                      <!-- 最大宽度设置 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">最大宽度</span>
                        <a-input-number v-model="getOutputConfig(output.name).mermaid_max_width" size="small" :min="300"
                          :max="1200" :step="50" class="flex-1" />
                        <span class="text-xs text-gray-500 ml-1">像素</span>
                      </div>

                      <!-- 复制图表代码按钮 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">复制代码按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).mermaid_show_copy_button" />
                        <span class="text-xs text-blue-500 ml-1">
                          <icon-copy class="mr-1" />复制代码
                        </span>
                      </div>

                      <!-- 下载SVG按钮 -->
                      <div class="flex items-center gap-2 mb-2">
                        <span class="text-xs text-gray-600 w-24">下载SVG按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).mermaid_show_download_button" />
                        <span class="text-xs text-green-500 ml-1">
                          <icon-download class="mr-1" />下载SVG
                        </span>
                      </div>

                      <!-- 导出图片按钮 -->
                      <div class="flex items-center gap-2">
                        <span class="text-xs text-gray-600 w-24">导出图片按钮</span>
                        <a-checkbox v-model="getOutputConfig(output.name).mermaid_show_export_image_button" />
                        <span class="text-xs text-orange-500 ml-1">
                          <icon-image class="mr-1" />导出图片
                        </span>
                      </div>
                    </div>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import {
  IconCheck,
  IconCodeBlock,
  IconCopy,
  IconDelete,
  IconDown,
  IconDownload,
  IconDragDotVertical,
  IconExclamationCircle,
  IconExport,
  IconFile,
  IconFontColors,
  IconHistory,
  IconImage,
  IconInfoCircle,
  IconLink,
  IconPlus,
  IconQuestionCircle,
  IconSwap,
  IconUnorderedList,
} from '@arco-design/web-vue/es/icon'

// 定义类型接口 (保留 NodeConfig.vue 内部需要的，与 props 相关的类型)
interface InputField {
  name: string
  type: string
  description?: string
  required: boolean
  value?: any
  properties?: Record<string, InputField>
  meta?: Record<string, any>
}

interface OutputField {
  name: string
  type: string
  description?: string
  value?: any
  properties?: Record<string, OutputField>
  meta?: Record<string, any>
}

interface WorkflowNode {
  id: string
  node_type: string
  title?: string
  description?: string
  inputs?: InputField[]
  outputs?: OutputField[]
}

// StructuredServiceConfigType - 在 NodeConfig.vue 本地定义，以匹配 props 和 emit 的使用
// 这个定义需要与 DetailView.vue 中的 StructuredServiceConfigType 保持一致
interface StructuredServiceConfigType {
  name: string
  description: string
  workflow_id: string
  status?: string
  config: {
    form: {
      template: string
      theme: string
      layout: string
    }
    inputs: { [key: string]: InputConfig } // 使用本地定义的 InputConfig
    outputs: { [key: string]: OutputItemConfig } // 使用本地定义的 OutputItemConfig
    display_config: {
      name: string
      description: string
      background: string
      text_effects: string[]
      avatar: string
      settings: {
        require_login: boolean
        collect_statistics: boolean
        max_execution_time: number
      }
    }
    // Potentially other fields if they exist in DetailView's StructuredServiceConfigType
  }
}

// InputConfig - 在 NodeConfig.vue 本地定义，以匹配 getInputConfig 的使用
interface InputConfig {
  componentType: string
  label: string
  placeholder: string
  required: boolean
  fileTypes?: string
  multiple?: boolean
  width?: number
  minRows?: number
  maxRows?: number
  options?: any[]
  isMultiple?: boolean // 这个在DetailView.vue的InputConfig中有，但这里getInputConfig返回类型没用到
  values?: any[]
  precision?: number
  inputType?: string
  isBooleanSelect?: boolean
  min?: number
  max?: number
  step?: number
  dateFormat?: string
  timeFormat?: string
  allowClear?: boolean
  validationType?: 'none' | 'email' | 'phone' | 'url' | 'password' | 'regex'
  validationPattern?: string
  validationMessage?: string
  codeLanguage?: string
  codeLanguages?: string[]
}

// OutputItemConfig - 这是我们希望 assistantConfig.config.outputs 使用的类型
interface OutputItemConfig {
  componentType: string
  label: string
  syntax_highlight: boolean
  auto_copy: boolean
  displayFormat: 'text' | 'markdown' | 'html' | 'json' | 'code' | 'mermaid' | 'image' | 'video' | 'file' | 'document'
  code_language?: string
  dateFormat?: string
  datetimeFormat?: string
  // HTML特有的配置项
  html_show_copy_button?: boolean
  html_show_download_button?: boolean
  html_show_export_image_button?: boolean
  // Mermaid特有的配置项
  mermaid_show_copy_button?: boolean
  mermaid_show_download_button?: boolean
  mermaid_show_export_image_button?: boolean
  mermaid_theme?: string
  mermaid_max_width?: number
}

// 声明props
const props = defineProps<{
  assistantConfig: StructuredServiceConfigType // 这会从父组件带来 StructuredServiceConfigType 的定义
  workflowLoading: boolean
  workflowName: string
  startNode: WorkflowNode | null
  endNode: WorkflowNode | null
  workflows: any[]
}>()

// 验证错误列表
const validationErrors = ref<ValidationError[]>([])

// 检查是否有可以修复的错误
const hasFixableErrors = computed(() => {
  return validationErrors.value.some((error) => error.fixable)
})

// 计算属性判断结构化服务是否已发布
const isPublished = computed(() => {
  return props.assistantConfig.status === 'published'
})

const isObjectType = (type?: string) => {
  const normalized = (type || '').toLowerCase()
  return normalized === 'object' || normalized === 'map' || normalized === 'json'
}

const flattenWorkflowInputs = (inputs: InputField[], parentPath = ''): InputField[] => {
  const flattened: InputField[] = []

  inputs.forEach((input) => {
    const fieldPath = parentPath ? `${parentPath}.${input.name}` : input.name
    const properties = input.properties || {}

    if (isObjectType(input.type) && Object.keys(properties).length > 0) {
      flattened.push(
        ...flattenWorkflowInputs(
          Object.entries(properties).map(([name, property]) => ({
            ...property,
            name,
            required: Boolean(property.required),
          })),
          fieldPath,
        ),
      )
      return
    }

    flattened.push({
      ...input,
      name: fieldPath,
      required: Boolean(input.required),
    })
  })

  return flattened
}

const displayInputs = computed(() => flattenWorkflowInputs(props.startNode?.inputs || []))

const defaultCodeLanguages = [
  'python',
  'javascript',
  'typescript',
  'java',
  'go',
  'rust',
  'c',
  'cpp',
  'csharp',
  'php',
  'ruby',
  'swift',
  'kotlin',
  'sql',
  'shell',
  'html',
  'css',
  'json',
  'yaml',
]

const isTextValidationComponent = (componentType?: string) => {
  return ['text', 'textarea', 'email', 'phone', 'url', 'password', 'regex'].includes(componentType || '')
}

// 声明事件
const emit = defineEmits<{
  (e: 'update:assistantConfig', value: StructuredServiceConfigType): void // 确保 StructuredServiceConfigType 能被正确解析
  (e: 'updateInputConfig'): void
  (e: 'updateStartNode', value: WorkflowNode): void
  (e: 'updateEndNode', value: WorkflowNode): void
}>()

// 拖拽相关变量和函数
const dragItem = ref<number | null>(null)

// 开始拖拽时记录被拖拽的项索引
const onDragStart = (index: number, event: DragEvent) => {
  dragItem.value = index
  // 设置拖拽源图像为空，以美化拖拽效果
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
  }
}

// 拖拽结束时重置状态
const onDragEnd = () => {
  dragItem.value = null
}

// 允许拖放的处理函数
const onDragOver = (event: DragEvent) => {
  event.preventDefault()
}

// 放置时处理项目重新排序
const onDrop = (index: number) => {
  if (dragItem.value === null || !props.startNode?.inputs) return
  if (dragItem.value === index) return
  const draggedInput = displayInputs.value[dragItem.value]
  const droppedInput = displayInputs.value[index]
  if (draggedInput?.name.includes('.') || droppedInput?.name.includes('.')) {
    dragItem.value = null
    return
  }

  // 创建新的副本
  const newInputs = [...props.startNode.inputs]
  // 重新排序逻辑
  const movedItem = newInputs.splice(dragItem.value, 1)[0]
  newInputs.splice(index, 0, movedItem)

  emit('updateStartNode', { ...props.startNode, inputs: newInputs })

  // 如果拖拽的是第一个参数，需要更新表单配置
  if (dragItem.value === 0 || index === 0) {
    emit('updateInputConfig')
  }

  // 拖拽完成重置状态
  dragItem.value = null
}

// 根据参数类型返回对应的颜色
const getTypeColor = (type: string): string => {
  if (type === 'string') return 'blue'
  if (type.includes('file')) return 'green'
  if (type.includes('list')) return 'orange'
  if (type === 'boolean') return 'purple'
  if (type.includes('int') || type.includes('float')) return 'cyan'
  if (type.includes('date')) return 'magenta'
  return 'gray'
}

// 拖拽相关变量和函数 - 输出字段
const dragOutputItem = ref<number | null>(null)

// 开始拖拽输出字段
const onOutputDragStart = (index: number, event: DragEvent) => {
  dragOutputItem.value = index
  // 设置拖拽源图像为空，以美化拖拽效果
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
  }
}

// 拖拽结束时重置状态
const onOutputDragEnd = () => {
  dragOutputItem.value = null
}

// 允许拖放的处理函数
const onOutputDragOver = (event: DragEvent) => {
  event.preventDefault()
}

// 放置时处理输出字段重新排序
const onOutputDrop = (index: number) => {
  if (dragOutputItem.value === null || !props.endNode?.outputs) return
  if (dragOutputItem.value === index) return

  // 创建新的副本
  const newOutputs = [...props.endNode.outputs]
  // 重新排序逻辑
  const movedItem = newOutputs.splice(dragOutputItem.value, 1)[0]
  newOutputs.splice(index, 0, movedItem)

  // 更新endNode
  const newEndNode = { ...props.endNode, outputs: newOutputs }

  // 拖拽完成重置状态
  dragOutputItem.value = null
}

// 获取或创建指定输出字段的配置
const getOutputConfig = (name: string): OutputItemConfig => {
  const currentStructuredServiceConfig = props.assistantConfig as StructuredServiceConfigType // 添加 as StructuredServiceConfigType
  const outputField = props.endNode?.outputs?.find((output) => output.name === name)
  const defaultDisplayFormat = getDefaultOutputDisplayFormat(outputField)
  const metaUi = outputField?.meta?.ui || {}

  // 检查顶层 config 对象是否存在
  if (!currentStructuredServiceConfig.config) {
    console.error('assistantConfig.config is undefined in NodeConfig.vue')
    // 返回一个符合 OutputItemConfig 的临时对象，表示数据错误
    return {
      componentType: 'text',
      label: name,
      syntax_highlight: false,
      auto_copy: true,
      displayFormat: defaultDisplayFormat,
      code_language: metaUi.code_language,
      dateFormat: metaUi.dateFormat || (outputField?.type?.toLowerCase() === 'date' ? 'YYYY-MM-DD' : undefined),
      datetimeFormat: metaUi.datetimeFormat || (outputField?.type?.toLowerCase() === 'datetime' ? 'YYYY-MM-DD HH:mm:ss' : undefined),
    }
  }

  let newOutputs = { ...(currentStructuredServiceConfig.config.outputs || {}) } as Record<
    string,
    OutputItemConfig
  > // 使用 as 进行类型断言
  let needsEmit = false

  if (!currentStructuredServiceConfig.config.outputs) {
    // 检查 currentStructuredServiceConfig.config.outputs
    newOutputs = {} // 初始化为空对象
    needsEmit = true
  }

  if (!newOutputs[name]) {
    newOutputs[name] = {
      componentType: 'text',
      label: name,
      syntax_highlight: isSyntaxHighlightable(defaultDisplayFormat),
      auto_copy: true,
      displayFormat: defaultDisplayFormat,
      // HTML特有的配置项，默认都为true
      html_show_copy_button: true,
      html_show_download_button: true,
      html_show_export_image_button: true,
      code_language: metaUi.code_language,
      dateFormat: metaUi.dateFormat || (outputField?.type?.toLowerCase() === 'date' ? 'YYYY-MM-DD' : undefined),
      datetimeFormat: metaUi.datetimeFormat || (outputField?.type?.toLowerCase() === 'datetime' ? 'YYYY-MM-DD HH:mm:ss' : undefined),
    }
    needsEmit = true
  }

  if (needsEmit) {
    const newConfig = {
      ...currentStructuredServiceConfig,
      config: {
        ...currentStructuredServiceConfig.config,
        outputs: newOutputs,
      },
    } as StructuredServiceConfigType // 断言为 StructuredServiceConfigType
    emit('update:assistantConfig', newConfig)
    // 由于 emit 是异步的，立即返回 newOutputs[name] 可能仍然是旧的 props 值
    // 为了确保 UI 立即响应，我们返回新创建/更新的这个特定条目
    return newOutputs[name]
  }

  return newOutputs[name] as OutputItemConfig // 添加类型断言确保返回类型正确
}

const setOutputDateFormat = (name: string, type: string, value: string) => {
  const config = getOutputConfig(name)
  if (type.toLowerCase() === 'date') {
    config.dateFormat = value || 'YYYY-MM-DD'
  } else {
    config.datetimeFormat = value || 'YYYY-MM-DD HH:mm:ss'
  }
}

const getDefaultOutputDisplayFormat = (field?: OutputField): OutputItemConfig['displayFormat'] => {
  const metaDisplayFormat = field?.meta?.ui?.displayFormat
  if (metaDisplayFormat) return metaDisplayFormat

  const normalizedType = (field?.type || 'string').toLowerCase()
  const semanticName = `${field?.name || ''} ${field?.description || ''}`.toLowerCase()
  if (
    normalizedType.includes('video') ||
    semanticName.includes('video') ||
    semanticName.includes('视频')
  ) return 'video'
  if (
    normalizedType.includes('image') ||
    semanticName.includes('image') ||
    semanticName.includes('图片')
  ) return 'image'
  if (
    normalizedType.includes('file') ||
    normalizedType.includes('document') ||
    normalizedType.includes('pdf') ||
    semanticName.includes('file') ||
    semanticName.includes('document') ||
    semanticName.includes('文档')
  ) {
    return 'document'
  }
  if (
    normalizedType.includes('json') ||
    normalizedType.includes('object') ||
    normalizedType.includes('dict') ||
    semanticName.includes('json')
  ) {
    return 'json'
  }
  if (
    normalizedType.includes('markdown') ||
    normalizedType.includes('md') ||
    semanticName.includes('markdown')
  ) return 'markdown'
  if (normalizedType.includes('html')) return 'html'
  if (normalizedType.includes('code')) return 'code'
  return 'text'
}

// 获取或创建指定输入字段的配置
const getInputConfig = (name: string): InputConfig => {
  const inputsConfig = props.assistantConfig.config?.inputs

  if (!inputsConfig || !inputsConfig[name]) {
    // 返回一个临时的、非响应式的默认对象
    const inputField = displayInputs.value.find((inp) => inp.name === name)
    const label = inputField?.description || name
    return {
      componentType: getDefaultComponentType(inputField?.type || 'string'),
      label: label,
      placeholder: `请输入${label}`,
      required: Boolean(inputField?.required),
      multiple: inputField?.type.toLowerCase().includes('list') || false,
      values: [],
      precision: 2,
      width: 24,
      minRows: 3,
      maxRows: 6,
      options: [],
      inputType: inputField?.type.toLowerCase() || 'string',
      isBooleanSelect: inputField?.type.toLowerCase() === 'boolean',
      step: 1,
      allowClear: true,
      dateFormat: 'YYYY-MM-DD',
      timeFormat: 'HH:mm:ss',
      fileTypes: '',
      validationType: 'none',
      validationPattern: '',
      validationMessage: '',
      codeLanguage: 'python',
      codeLanguages: [...defaultCodeLanguages],
    }
  }

  const config = inputsConfig[name]

  // 假设 DetailView.vue 已经正确初始化了 config.required
  // 如果 config.required 在这里是 undefined，说明 DetailView.vue 的逻辑有缺陷
  if (config.required === undefined) {
    // 不在此处进行 config.required = false 的赋值，以避免直接的 prop 修改
    // Vue 的 v-model 在绑定到 undefined 时行为可能不理想，理想情况是 DetailView 确保其定义
  }

  // 保留对其他UI相关字段的默认值设置逻辑 (如果它们缺失)
  // 注意：这些仍然是 prop 修改，理想情况下也应由 DetailView 处理或通过事件更新
  const inputFieldForDefaults = displayInputs.value.find((inp) => inp.name === name)
  if (config.componentType === undefined) {
    config.componentType = getDefaultComponentType(inputFieldForDefaults?.type || 'string')
  }
  if (config.label === undefined) {
    config.label = inputFieldForDefaults?.description || name
  }
  if (config.placeholder === undefined && config.label) {
    // 确保 label 存在才用它生成 placeholder
    config.placeholder = `请输入${config.label}`
  } else if (config.placeholder === undefined) {
    config.placeholder = `请输入${name}`
  }

  if (inputFieldForDefaults?.type.toLowerCase().includes('list') && !Array.isArray(config.values)) {
    config.values = []
  }
  if (inputFieldForDefaults?.required) {
    config.required = true
  }
  if (config.validationType === undefined) {
    config.validationType = 'none'
  }
  if (config.validationPattern === undefined) {
    config.validationPattern = ''
  }
  if (config.validationMessage === undefined) {
    config.validationMessage = ''
  }
  if (config.codeLanguage === undefined) {
    config.codeLanguage = 'python'
  }
  if (!Array.isArray(config.codeLanguages)) {
    config.codeLanguages = [...defaultCodeLanguages]
  }
  // 可以根据需要添加其他UI字段的默认值初始化逻辑，例如：
  // if (config.width === undefined) { config.width = 24; }
  // if (config.precision === undefined && (config.inputType === 'float' || config.inputType?.includes('list[float]'))) { config.precision = 2; }

  return config
}

// 根据类型获取默认组件类型
const getDefaultComponentType = (inputType: string): string => {
  const type = inputType.toLowerCase()
  if (type === 'string') return 'text'
  if (type === 'int' || type === 'float') return 'number'
  if (type === 'boolean') return 'select' // 布尔类型常用下拉选择"是/否"
  if (type === 'date') return 'date'
  if (type === 'datetime') return 'datetime'
  if (type === 'file' || type.includes('list[file]')) return 'upload'
  if (type === 'list[boolean]') return 'multiselect'
  if (type.includes('list[')) return 'input-tag' // 其他列表类型默认为输入标签
  return 'text' // 默认为文本输入
}

const fileTypesArray = ref<Record<string, string[]>>({})

// 将字符串格式的文件类型转换为数组
function initFileTypesArray() {
  if (displayInputs.value.length > 0) {
    displayInputs.value.forEach((input) => {
      const config = getInputConfig(input.name)
      if (config.fileTypes) {
        fileTypesArray.value[input.name] = config.fileTypes
          .split(',')
          .map((type) => type.trim())
          .filter(Boolean)
      } else {
        fileTypesArray.value[input.name] = []
      }
    })
  }
}

// 当文件类型数组变化时，更新配置中的字符串格式
function updateFileTypes(inputName: string) {
  if (!fileTypesArray.value[inputName]) {
    fileTypesArray.value[inputName] = []
  }

  // 去重
  fileTypesArray.value[inputName] = [...new Set(fileTypesArray.value[inputName])]

  const config = getInputConfig(inputName)
  config.fileTypes = fileTypesArray.value[inputName]?.join(',') || ''
}

// 添加文件类型
function addFileType(inputName: string, types: string) {
  // 确保数组初始化
  if (!fileTypesArray.value[inputName]) {
    fileTypesArray.value[inputName] = []
  }

  // 分割多个文件类型
  const newTypes = types
    .split(',')
    .map((type) => type.trim())
    .filter(Boolean)

  // 添加新类型，避免重复
  newTypes.forEach((type) => {
    if (!fileTypesArray.value[inputName].includes(type)) {
      fileTypesArray.value[inputName].push(type)
    }
  })

  // 更新配置
  updateFileTypes(inputName)
}

// 监听startNode变化，初始化文件类型数组
watch(
  () => displayInputs.value,
  () => {
    initFileTypesArray()
  },
  { immediate: true, deep: true },
)

// 监听assistantConfig变化，初始化文件类型数组
watch(
  () => props.assistantConfig.config.inputs,
  () => {
    initFileTypesArray()
  },
  { immediate: true, deep: true },
)

// 添加选项
function addOption(inputName: string) {
  const config = getInputConfig(inputName)
  if (!config.options) {
    config.options = []
  }
  config.options.push(`选项${config.options.length + 1}`)
}

// 删除选项
function removeOption(inputName: string, index: number) {
  const config = getInputConfig(inputName)
  if (config.options && config.options.length > index) {
    config.options.splice(index, 1)
  }
}

// 更新输入属性值
function updateInputProperty<K extends keyof InputConfig>(
  inputName: string,
  property: K,
  value: InputConfig[K],
) {
  const config = getInputConfig(inputName)
  if (config) {
    config[property] = value
  }
}

// 定义可用的变量类型
const VALID_VARIABLE_TYPES = [
  'string',
  'int',
  'float',
  'boolean',
  'date',
  'datetime',
  'file',
  'text',
  'json',
  'object',
  'map',
  'list[string]',
  'list[int]',
  'list[float]',
  'list[boolean]',
  'list[file]',
]

// 验证错误接口
interface ValidationError {
  fieldName: string
  type: string
  message: string
  fixable: boolean
  fix?: () => void
}

// 验证节点数据
const validateNodeData = () => {
  const errors: ValidationError[] = []

  // 验证开始节点的输入字段
  if (displayInputs.value.length > 0) {
    displayInputs.value.forEach((input) => {
      // 特殊处理 list[BOOLEAN] 类型
      let normalizedType = input.type.toLowerCase()
      let suggestedFixType = normalizedType

      if (normalizedType.startsWith('list[') && normalizedType.endsWith(']')) {
        let innerType = normalizedType.substring(5, normalizedType.length - 1)
        if (innerType === 'boolean') {
          suggestedFixType = 'list[boolean]'
        } else if (VALID_VARIABLE_TYPES.includes(`list[${innerType}]`)) {
          suggestedFixType = `list[${innerType}]`
        }
      }

      // 检查类型是否有效
      if (!VALID_VARIABLE_TYPES.includes(suggestedFixType)) {
        errors.push({
          fieldName: input.name,
          type: input.type, // original type
          message: `输入字段 "${input.name}" 的类型 "${input.type}" 无效。`,
          fixable: false, // Cannot offer a direct fix if suggestedFixType itself is not in VALID_VARIABLE_TYPES
          fix: undefined,
        })
      } else if (input.type !== suggestedFixType) {
        // Original type is different from the standardized/corrected form, which is valid.
        errors.push({
          fieldName: input.name,
          type: input.type,
          message: `输入字段 "${input.name}" 的类型 "${input.type}" 无效。应为 "${suggestedFixType}"`,
          fixable: true,
          fix: () => {
            Message.warning('子属性类型需要在工作流定义中修复后重新导入')
          },
        })
      }
    })
  }

  // 验证结束节点的输出字段
  if (props.endNode?.outputs) {
    props.endNode.outputs.forEach((output, index) => {
      // 特殊处理 list[BOOLEAN] 类型
      let normalizedType = output.type.toLowerCase()
      let suggestedFixType = normalizedType

      if (normalizedType.startsWith('list[') && normalizedType.endsWith(']')) {
        let innerType = normalizedType.substring(5, normalizedType.length - 1)
        if (innerType === 'boolean') {
          suggestedFixType = 'list[boolean]'
        } else if (VALID_VARIABLE_TYPES.includes(`list[${innerType}]`)) {
          suggestedFixType = `list[${innerType}]`
        }
      }

      // 检查类型是否有效
      if (!VALID_VARIABLE_TYPES.includes(suggestedFixType)) {
        errors.push({
          fieldName: output.name,
          type: output.type, // original type
          message: `输出字段 "${output.name}" 的类型 "${output.type}" 无效。`,
          fixable: false,
          fix: undefined,
        })
      } else if (output.type !== suggestedFixType) {
        errors.push({
          fieldName: output.name,
          type: output.type,
          message: `输出字段 "${output.name}" 的类型 "${output.type}" 无效。应为 "${suggestedFixType}"`,
          fixable: true,
          fix: () => {
            if (props.endNode) {
              // 创建新的节点副本而不是直接修改props
              const updatedOutputs = [...(props.endNode.outputs || [])]
              updatedOutputs[index] = { ...updatedOutputs[index], type: suggestedFixType }

              const updatedNode: WorkflowNode = {
                ...props.endNode,
                outputs: updatedOutputs,
              }

              // 通过事件通知父组件更新数据
              emit('updateEndNode', updatedNode)
              Message.success(
                `已将 "${output.name}" 的类型从 "${output.type}" 修复为 "${suggestedFixType}"`,
              )
              validateNodeData() // 重新验证
            }
          },
        })
      }
    })
  }

  validationErrors.value = errors
  return errors.length === 0
}

// 修复验证错误
const fixValidationError = (error: ValidationError) => {
  if (error.fixable && error.fix) {
    error.fix()
  }
}

// 自动修复所有可修复的错误
const fixAllErrors = () => {
  const fixableErrors = validationErrors.value.filter((e) => e.fixable && e.fix)
  if (fixableErrors.length === 0) return

  fixableErrors.forEach((error) => {
    if (error.fix) error.fix()
  })

  Message.success(`成功修复 ${fixableErrors.length} 个类型错误`)
}

// 监听节点数据变化，进行验证
watch(
  [() => props.startNode, () => props.endNode],
  () => {
    validateNodeData()
  },
  { immediate: true, deep: true },
)

// 初始化时验证节点数据
onMounted(() => {
  validateNodeData()
})

// 添加草稿保存状态
const lastValidConfig = ref<{
  startNode?: WorkflowNode | null
  endNode?: WorkflowNode | null
} | null>(null)

// 添加route以便获取structuredServiceId
const route = useRoute()
const structuredServiceId = computed(() => {
  const id = String(route.params?.structured_service_id || '')
  return id === 'undefined' ? '' : id
})

// 添加自动保存状态变量
const autoSaveTimer = ref<NodeJS.Timeout | null>(null)
const autoSaveDelay = 1500 // 1.5秒延迟，防止频繁保存
const autoSaveInProgress = ref(false)

// 监听配置变化，自动保存
watch(
  () => props.assistantConfig.config,
  () => {
    // 检查structuredServiceId是否有效
    if (!structuredServiceId.value || structuredServiceId.value === 'undefined') return

    // 清除之前的定时器
    if (autoSaveTimer.value) {
      clearTimeout(autoSaveTimer.value)
    }

    // 直接触发事件通知父组件进行保存
    emit('update:assistantConfig', props.assistantConfig)
  },
  { deep: true },
)

// 组件卸载前清除定时器
onBeforeUnmount(() => {
  if (autoSaveTimer.value) {
    clearTimeout(autoSaveTimer.value)
    autoSaveTimer.value = null
  }
})

// 恢复上次有效配置（如果有）
const restoreLastValidConfig = () => {
  if (lastValidConfig.value) {
    if (lastValidConfig.value.startNode) {
      emit('updateStartNode', lastValidConfig.value.startNode)
    }
    if (lastValidConfig.value.endNode) {
      emit('updateEndNode', lastValidConfig.value.endNode)
    }
    Message.success('已恢复上次有效配置')
    validateNodeData()
  } else {
    Message.warning('没有可恢复的配置')
  }
}

// 监听节点变化保存最后有效配置
watch(
  [() => props.startNode, () => props.endNode],
  () => {
    // 无验证错误时保存有效配置
    if (validationErrors.value.length === 0) {
      lastValidConfig.value = {
        startNode: JSON.parse(JSON.stringify(props.startNode)),
        endNode: JSON.parse(JSON.stringify(props.endNode)),
      }

      // 自动保存通过autoSaveDraftConfig函数实现
    }
  },
  { deep: true },
)

// 初始化时保存初始配置（如果有效）
onMounted(() => {
  validateNodeData()
  if (validationErrors.value.length === 0 && props.startNode && props.endNode) {
    lastValidConfig.value = {
      startNode: JSON.parse(JSON.stringify(props.startNode)),
      endNode: JSON.parse(JSON.stringify(props.endNode)),
    }
  }
})

// 检查选项是否为空的方法
const hasEmptyOptions = (inputName: string): boolean => {
  const config = props.assistantConfig.config.inputs?.[inputName]
  return !!config && (!config.options || config.options.length === 0)
}

// 获取输入类型标签
const getInputTypeLabel = (inputType?: string): string => {
  if (!inputType) return '未知类型'

  const typeLabels: Record<string, string> = {
    string: '文本',
    int: '整数',
    float: '小数',
    boolean: '布尔值',
    date: '日期',
    datetime: '日期时间',
    file: '文件',
    'list[string]': '文本列表',
    'list[int]': '整数列表',
    'list[float]': '小数列表',
    'list[boolean]': '布尔值列表',
    'list[file]': '文件列表',
  }

  const key = inputType.toLowerCase()
  return typeof typeLabels[key] === 'string' ? typeLabels[key] : '未知类型'
}

// 检查输入类型是否兼容
const isInputTypeCompatible = (fieldType?: string, inputType?: string): boolean => {
  if (!fieldType || !inputType) return false

  const fieldTypeLower = fieldType.toLowerCase()
  const inputTypeLower = inputType.toLowerCase()

  // 列表类型特殊处理
  if (fieldTypeLower.includes('list[int]') && inputTypeLower === 'int') return true
  if (fieldTypeLower.includes('list[float]') && inputTypeLower === 'float') return true

  const compatibleTypes = [
    'string',
    'int',
    'float',
    'boolean',
    'date',
    'datetime',
    'file',
    'list[string]',
    'list[int]',
    'list[float]',
    'list[boolean]',
    'list[file]',
  ]
  return compatibleTypes.includes(fieldTypeLower) && compatibleTypes.includes(inputTypeLower)
}

// 获取现有标签
const getExistingTags = (inputName: string): string[] => {
  const config = getInputConfig(inputName)
  // 从组件的值中获取现有标签
  const tags = config?.values || []
  return tags.map((tag) => String(tag))
}

// 检查单个标签是否有效
const isValidTag = (input: InputField, tag: any): boolean => {
  if (tag === undefined || tag === null) return false

  const tagStr = String(tag)
  const fieldType = input.type.toLowerCase()

  if (fieldType.includes('list[int]')) {
    // 整数列表只能是整数
    return /^-?\d+$/.test(tagStr)
  } else if (fieldType.includes('list[float]')) {
    // 浮点数列表只能是数字
    return /^-?\d*(\.\d+)?$/.test(tagStr)
  }

  // 其他类型默认有效
  return true
}

// 检查并显示无效标签
const checkAndShowInvalidTags = (input: InputField): boolean => {
  const config = getInputConfig(input.name)
  if (!config || !config.values || config.values.length === 0) {
    Message.info('当前没有已添加的标签')
    return false
  }

  // 检查所有标签
  const invalidTags: string[] = []
  config.values.forEach((tag) => {
    if (!isValidTag(input, tag)) {
      invalidTags.push(String(tag))
    }
  })

  if (invalidTags.length > 0) {
    let typeName = ''
    const fieldType = input.type.toLowerCase()
    if (fieldType.includes('list[int]')) typeName = '整数'
    else if (fieldType.includes('list[float]')) typeName = '浮点数'

    Message.warning({
      content: `发现 ${invalidTags.length} 个不符合${typeName}类型的标签：${invalidTags.join(', ')}`,
      duration: 5000,
      closable: true,
    })
    return true
  } else {
    Message.success('所有标签类型检查正确')
    return false
  }
}

// 检查是否有无效值
const hasInvalidValues = (input: InputField): boolean => {
  const config = getInputConfig(input.name)
  if (!config || !config.values || config.values.length === 0) return false

  // 检查所有标签
  return config.values.some((tag) => !isValidTag(input, tag))
}

// 移除无效标签
const removeInvalidTagsForInput = (input: InputField) => {
  const config = getInputConfig(input.name)
  if (!config || !config.values) return

  // 移除前数量
  const beforeCount = config.values.length

  // 过滤无效标签
  config.values = config.values.filter((tagValue: any) => isValidTag(input, tagValue))

  // 移除数量
  const removedCount = beforeCount - config.values.length

  // 通知
  const fieldType = input.type.toLowerCase()
  let typeName = ''
  if (fieldType.includes('list[int]')) typeName = '整数'
  else if (fieldType.includes('list[float]')) typeName = '浮点数'

  if (removedCount > 0) {
    Message.success(`已清除 ${removedCount} 个不符合${typeName}类型的标签`)
  } else {
    Message.info('没有找到不符合类型的标签')
  }
}

// 监听输入类型变化，确保列表类型的输入类型正确
watch(
  () => displayInputs.value,
  (newInputs) => {
    if (!newInputs.length) return

    // 遍历所有输入字段
    newInputs.forEach((input) => {
      if (!input) return

      // 调用getInputConfig确保inputType正确设置
      getInputConfig(input.name)
    })
  },
  { immediate: true, deep: true },
)

// 检查输入字段是否有效
const inputIsValid = (input: any): input is InputField => {
  return input && typeof input === 'object' && typeof input.name === 'string'
}

// 判断特定格式是否应该启用语法高亮
const isSyntaxHighlightable = (format: string | undefined): boolean => {
  if (!format) return false
  return ['json', 'html', 'code', 'markdown', 'mermaid'].includes(format.toLowerCase())
}

// 当显示格式改变时，自动更新语法高亮选项和HTML相关配置
const onDisplayFormatChange = (outputName: string) => {
  const outputConfig = getOutputConfig(outputName)

  // 更新语法高亮选项
  outputConfig.syntax_highlight = isSyntaxHighlightable(outputConfig.displayFormat)

  // 如果显示格式是HTML，确保HTML相关按钮配置项已初始化为默认值true
  if (outputConfig.displayFormat === 'html') {
    outputConfig.html_show_copy_button = outputConfig.html_show_copy_button !== false
    outputConfig.html_show_download_button = outputConfig.html_show_download_button !== false
    outputConfig.html_show_export_image_button =
      outputConfig.html_show_export_image_button !== false
  }

  // 如果显示格式是Mermaid，确保Mermaid相关配置项已初始化为默认值
  if (outputConfig.displayFormat === 'mermaid') {
    outputConfig.mermaid_show_copy_button = outputConfig.mermaid_show_copy_button !== false
    outputConfig.mermaid_show_download_button = outputConfig.mermaid_show_download_button !== false
    outputConfig.mermaid_show_export_image_button =
      outputConfig.mermaid_show_export_image_button !== false
    outputConfig.mermaid_theme = outputConfig.mermaid_theme || 'default'
    outputConfig.mermaid_max_width = outputConfig.mermaid_max_width || 800
  }
}
</script>

<style scoped>
/* 拖拽相关样式 */
.cursor-move {
  cursor: move;
}

/* 字段卡片悬停效果 */
.bg-gray-50:hover {
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.1);
  transition: all 0.2s ease;
}

/* 工作流链接样式 */
.workflow-link {
  transition: all 0.2s ease;
  position: relative;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.workflow-link:hover {
  box-shadow: 0 2px 5px rgba(59, 130, 246, 0.2);
}

/* 验证错误样式 */
.error-message {
  color: #f53f3f;
  font-size: 0.875rem;
  margin-top: 0.25rem;
}

.error-field {
  border-color: #f53f3f !important;
}
</style>
