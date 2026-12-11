# Go slices

A slice is a view of part of an array. It has a pointer to the first element,
a length (`len`), and a capacity (`cap`, the room from that element to the end
of the array).

## Sharing

Slicing does not copy elements.

```go
a := []int{1, 2, 3}
b := a[:2]
b[0] = 9 // a[0] is now 9 too
```

## Append

`append` returns a slice, so keep the result: `s = append(s, v)`.

- If there is spare capacity, it writes into the same array.
- If not, it copies the elements to a new, larger array.

```go
b = append(b, 7) // b has spare capacity, so a[2] is now 7
```

## Avoid surprises

- Copy with `slices.Clone(s)` (Go 1.21 or later) or with `copy`.
- `a[:2:2]` sets capacity to 2, so the next `append` makes a new array.
- A `nil` slice has length 0, and you can append to it.
