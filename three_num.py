def three_sum(nums: list[int], m: int) -> list[list[int]]:
    """
    给定整型数组 A（元素可重复），以及目标值 t ∈ A。
    求解所有不重复的三元组 (a, b, c)，满足：
      - a, b, c 取自 A 的不同位置（下标互不相同）
      - a, b, c 的值两两不同（a ≠ b ≠ c，即值互异）
      - a + b + c = t
    返回结果按升序排列，且不包含重复三元组。

    若 m 不在 nums 中，直接返回空列表（无解）。
    时间复杂度：O(n^2)，空间复杂度：O(1)（不计结果存储空间）。
    """
    if not nums or len(nums) < 3:
        return []

    # 要求 t ∈ A；若不属于，直接判定无解
    if m not in nums:
        return []

    nums.sort()
    n = len(nums)
    result = []

    for i in range(n - 2):
        # 去重：同一数值作为固定点只处理一次
        if i > 0 and nums[i] == nums[i - 1]:
            continue

        # 剪枝1：当前最小三数之和已大于 m，后续更不可能
        if nums[i] + nums[i + 1] + nums[i + 2] > m:
            break

        # 剪枝2：当前数与最大两数之和仍小于 m，跳过当前 i
        if nums[i] + nums[n - 2] + nums[n - 1] < m:
            continue

        left, right = i + 1, n - 1
        while left < right:
            total = nums[i] + nums[left] + nums[right]

            if total < m:
                left += 1
            elif total > m:
                right -= 1
            else:
                # 只有三个值两两不同时才加入结果
                if nums[i] != nums[left] and nums[left] != nums[right]:
                    result.append([nums[i], nums[left], nums[right]])

                # 跳过重复的 left / right（位置去重）
                while left < right and nums[left] == nums[left + 1]:
                    left += 1
                while left < right and nums[right] == nums[right - 1]:
                    right -= 1

                left += 1
                right -= 1

    return result
